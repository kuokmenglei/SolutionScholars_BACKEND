# IMPORTANT: Before modifying this file, please update CHANGELOG.md with a summary of your changes. Also, make clear comments about every change in this file and what it was replacing so that we don't end up trying the same fixes repeatedly.

from pymongo import MongoClient
from datetime import datetime
from bson from .utils.auth_utils import hash_password, verify_passwordId
import hashlib

class Database:
    def __init__(self, uri):
        self.client = MongoClient(uri)
        self.db = self.client.solution_scholars
        
    def get_collection(self, name):
        return self.db[name]

class User:
    def __init__(self, db):
        self.collection = db.get_collection('users')
    
    def create_user(self, email, password, first_name, last_name, role):
        """Create a new user with hashed password"""
        # Hash the password
        hashed_password = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

        
        user_data = {
            'email': email,
            'password': hashed_password,
            'first_name': first_name,
            'last_name': last_name,
            'role': role,  # 'student', 'scholar', 'nonprofit', 'admin'
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow(),
            'is_active': True
        }
        
        result = self.collection.insert_one(user_data)
        return str(result.inserted_id)
    
    def find_by_email(self, email):
        """Find user by email"""
        return self.collection.find_one({'email': email})
    
    def find_by_id(self, user_id):
        """Find user by ID"""
        return self.collection.find_one({'_id': ObjectId(user_id)})
    
    def verify_password(self, password, hashed_password):
        """Verify password against hash"""
        return hashed_password == hashlib.sha256(password.encode("utf-8")).hexdigest()


    
    def update_user(self, user_id, update_data):
        """Update user data"""
        update_data['updated_at'] = datetime.utcnow()
        return self.collection.update_one(
            {'_id': ObjectId(user_id)}, 
            {'$set': update_data}
        )

class Project:
    def __init__(self, db):
        self.collection = db.get_collection('projects')
    
    def create_project(self, title, description, nonprofit_id, requirements=None, deadline=None):
        """Create a new project"""
        project_data = {
            'title': title,
            'description': description,
            'nonprofit_id': ObjectId(nonprofit_id),
            'requirements': requirements or [],
            'deadline': deadline,
            'status': 'open',  # 'open', 'in_progress', 'completed', 'cancelled'
            'assigned_students': [],
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }
        
        result = self.collection.insert_one(project_data)
        return str(result.inserted_id)
    
    def find_by_id(self, project_id):
        """Find project by ID"""
        return self.collection.find_one({'_id': ObjectId(project_id)})
    
    def find_by_nonprofit(self, nonprofit_id):
        """Find projects by nonprofit"""
        return list(self.collection.find({'nonprofit_id': ObjectId(nonprofit_id)}))
    
    def find_open_projects(self):
        """Find all open projects"""
        return list(self.collection.find({'status': 'open'}))
    
    def assign_student(self, project_id, student_id):
        """Assign a student to a project"""
        return self.collection.update_one(
            {'_id': ObjectId(project_id)},
            {
                '$push': {'assigned_students': ObjectId(student_id)},
                '$set': {'status': 'in_progress', 'updated_at': datetime.utcnow()}
            }
        )
    
    def update_project(self, project_id, update_data):
        """Update project data"""
        update_data['updated_at'] = datetime.utcnow()
        return self.collection.update_one(
            {'_id': ObjectId(project_id)}, 
            {'$set': update_data}
        )

class Task:
    def __init__(self, db):
        self.collection = db.get_collection('tasks')
    
    def create_task(self, project_id, title, description, assigned_to=None, deadline=None):
        """Create a new task"""
        task_data = {
            'project_id': ObjectId(project_id),
            'title': title,
            'description': description,
            'assigned_to': ObjectId(assigned_to) if assigned_to else None,
            'deadline': deadline,
            'status': 'pending',  # 'pending', 'in_progress', 'completed'
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }
        
        result = self.collection.insert_one(task_data)
        return str(result.inserted_id)
    
    def find_by_project(self, project_id):
        """Find tasks by project"""
        return list(self.collection.find({'project_id': ObjectId(project_id)}))
    
    def find_by_user(self, user_id):
        """Find tasks assigned to a user"""
        return list(self.collection.find({'assigned_to': ObjectId(user_id)}))
    
    def update_task(self, task_id, update_data):
        """Update task data"""
        update_data['updated_at'] = datetime.utcnow()
        return self.collection.update_one(
            {'_id': ObjectId(task_id)}, 
            {'$set': update_data}
        )

class Message:
    def __init__(self, db):
        self.collection = db.get_collection('messages')
    
    def create_message(self, project_id, sender_id, content):
        """Create a new message"""
        message_data = {
            'project_id': ObjectId(project_id),
            'sender_id': ObjectId(sender_id),
            'content': content,
            'timestamp': datetime.utcnow()
        }
        
        result = self.collection.insert_one(message_data)
        return str(result.inserted_id)
    
    def find_by_project(self, project_id, limit=50):
        """Find messages by project"""
        return list(self.collection.find(
            {'project_id': ObjectId(project_id)}
        ).sort('timestamp', -1).limit(limit))

class Milestone:
    def __init__(self, db):
        self.collection = db.get_collection('milestones')
    
    def create_milestone(self, project_id, title, description, deadline):
        """Create a new milestone"""
        milestone_data = {
            'project_id': ObjectId(project_id),
            'title': title,
            'description': description,
            'deadline': deadline,
            'status': 'pending',  # 'pending', 'completed'
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }
        
        result = self.collection.insert_one(milestone_data)
        return str(result.inserted_id)
    
    def find_by_project(self, project_id):
        """Find milestones by project"""
        return list(self.collection.find({'project_id': ObjectId(project_id)}))
    
    def update_milestone(self, milestone_id, update_data):
        """Update milestone data"""
        update_data['updated_at'] = datetime.utcnow()
        return self.collection.update_one(
            {'_id': ObjectId(milestone_id)}, 
            {'$set': update_data}
        )

class ProgressReport:
    def __init__(self, db):
        self.collection = db.get_collection('progress_reports')
    
    def create_report(self, project_id, student_id, content, milestone_id=None):
        """Create a new progress report"""
        report_data = {
            'project_id': ObjectId(project_id),
            'student_id': ObjectId(student_id),
            'milestone_id': ObjectId(milestone_id) if milestone_id else None,
            'content': content,
            'created_at': datetime.utcnow()
        }
        
        result = self.collection.insert_one(report_data)
        return str(result.inserted_id)
    
    def find_by_project(self, project_id):
        """Find progress reports by project"""
        return list(self.collection.find({'project_id': ObjectId(project_id)}))
    
    def find_by_student(self, student_id):
        """Find progress reports by student"""
        return list(self.collection.find({'student_id': ObjectId(student_id)}))

class Resource:
    def __init__(self, db):
        self.collection = db.get_collection('resources')
    
    def create_resource(self, title, description, file_path, uploaded_by, project_id=None):
        """Create a new resource"""
        resource_data = {
            'title': title,
            'description': description,
            'file_path': file_path,
            'uploaded_by': ObjectId(uploaded_by),
            'project_id': ObjectId(project_id) if project_id else None,
            'created_at': datetime.utcnow()
        }
        
        result = self.collection.insert_one(resource_data)
        return str(result.inserted_id)
    
    def find_by_project(self, project_id):
        """Find resources by project"""
        return list(self.collection.find({'project_id': ObjectId(project_id)}))
    
    def search_resources(self, query):
        """Search resources by title or description"""
        return list(self.collection.find({
            '$or': [
                {'title': {'$regex': query, '$options': 'i'}},
                {'description': {'$regex': query, '$options': 'i'}}
            ]
        }))
    
    def find_all(self):
        """Find all resources"""
        return list(self.collection.find({}))

