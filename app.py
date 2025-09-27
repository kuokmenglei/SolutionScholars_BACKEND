# IMPORTANT: Before modifying this file, please update CHANGELOG.md with a summary of your changes. Also, make clear comments about every change in this file and what it was replacing so that we don't end up trying the same fixes repeatedly.

from flask import Flask, request, jsonify
from flask_cors import CORS
import jwt
from datetime import datetime, timedelta
from functools import wraps
import logging
import os

from config import Config
from models import Database, User, Project, Task, Message, Milestone, ProgressReport, Resource

# Configure logging for debug purposes
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)

# Enable CORS for all routes
CORS(app, origins="*")

# Initialize database
db = Database(app.config['MONGO_URI'])
user_model = User(db)
project_model = Project(db)
task_model = Task(db)
message_model = Message(db)
milestone_model = Milestone(db)
progress_report_model = ProgressReport(db)
resource_model = Resource(db)

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            logger.debug("No token provided in request")
            return jsonify({'message': 'Token is missing!'}), 401
        
        try:
            # Remove 'Bearer ' prefix if present
            if token.startswith('Bearer '):
                token = token[7:]
            
            data = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms=['HS256'])
            current_user = user_model.find_by_id(data['user_id'])
            
            if not current_user:
                logger.debug(f"User not found for token: {data['user_id']}")
                return jsonify({'message': 'Token is invalid!'}), 401
                
        except jwt.ExpiredSignatureError:
            logger.debug("Token has expired")
            return jsonify({'message': 'Token has expired!'}), 401
        except jwt.InvalidTokenError:
            logger.debug("Invalid token provided")
            return jsonify({'message': 'Token is invalid!'}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    logger.debug("Health check requested")
    return jsonify({'status': 'healthy', 'timestamp': datetime.utcnow().isoformat()})

@app.route('/api/auth/register', methods=['POST'])
def register():
    """Register a new user"""
    try:
        data = request.get_json()
        logger.debug(f"Registration attempt for email: {data.get('email')}")
        
        # Validate required fields
        required_fields = ['email', 'password', 'first_name', 'last_name', 'role']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'message': f'{field} is required'}), 400
        
        # Check if user already exists
        existing_user = user_model.find_by_email(data['email'])
        if existing_user:
            logger.debug(f"User already exists: {data['email']}")
            return jsonify({'message': 'User already exists'}), 400
        
        # Validate role
        valid_roles = ['student', 'scholar', 'nonprofit', 'admin']
        if data['role'] not in valid_roles:
            return jsonify({'message': 'Invalid role'}), 400
        
        # Create user
        user_id = user_model.create_user(
            email=data['email'],
            password=data['password'],
            first_name=data['first_name'],
            last_name=data['last_name'],
            role=data['role']
        )
        
        logger.debug(f"User created successfully: {user_id}")
        return jsonify({'message': 'User created successfully', 'user_id': user_id}), 201
        
    except Exception as e:
        logger.error(f"Registration error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Login user and return JWT token"""
    try:
        data = request.get_json()
        logger.debug(f"Login attempt for email: {data.get('email')}")
        
        if not data.get('email') or not data.get('password'):
            return jsonify({'message': 'Email and password are required'}), 400
        
        # Find user
        user = user_model.find_by_email(data['email'])
        if not user:
            logger.debug(f"User not found: {data['email']}")
            return jsonify({'message': 'Invalid credentials'}), 401
        
        # Verify password
        if not user_model.verify_password(data['password'], user['password']):
            logger.debug(f"Invalid password for user: {data['email']}")
            return jsonify({'message': 'Invalid credentials'}), 401
        
        # Generate JWT token
        token = jwt.encode({
            'user_id': str(user['_id']),
            'email': user['email'],
            'role': user['role'],
            'exp': datetime.utcnow() + timedelta(seconds=app.config['JWT_ACCESS_TOKEN_EXPIRES'])
        }, app.config['JWT_SECRET_KEY'], algorithm='HS256')
        
        logger.debug(f"Login successful for user: {data['email']}")
        return jsonify({
            'token': token,
            'user': {
                'id': str(user['_id']),
                'email': user['email'],
                'first_name': user['first_name'],
                'last_name': user['last_name'],
                'role': user['role']
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/users/profile', methods=['GET'])
@token_required
def get_profile(current_user):
    """Get current user profile"""
    try:
        logger.debug(f"Profile requested for user: {current_user['email']}")
        return jsonify({
            'user': {
                'id': str(current_user['_id']),
                'email': current_user['email'],
                'first_name': current_user['first_name'],
                'last_name': current_user['last_name'],
                'role': current_user['role'],
                'created_at': current_user['created_at'].isoformat()
            }
        }), 200
    except Exception as e:
        logger.error(f"Get profile error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects', methods=['GET'])
@token_required
def get_projects(current_user):
    """Get projects based on user role"""
    try:
        logger.debug(f"Projects requested by user: {current_user['email']} (role: {current_user['role']})")
        
        if current_user['role'] == 'nonprofit':
            # Nonprofit sees their own projects
            projects = project_model.find_by_nonprofit(str(current_user['_id']))
        elif current_user['role'] in ['student', 'scholar']:
            # Students and scholars see open projects
            projects = project_model.find_open_projects()
        else:
            # Admin sees all projects
            projects = list(db.get_collection('projects').find({}))
        
        # Convert ObjectId to string for JSON serialization
        for project in projects:
            project['_id'] = str(project['_id'])
            project['nonprofit_id'] = str(project['nonprofit_id'])
            project['assigned_students'] = [str(student_id) for student_id in project.get('assigned_students', [])]
            if project.get('created_at'):
                project['created_at'] = project['created_at'].isoformat()
            if project.get('updated_at'):
                project['updated_at'] = project['updated_at'].isoformat()
            if project.get('deadline'):
                project['deadline'] = project['deadline'].isoformat()
        
        logger.debug(f"Returning {len(projects)} projects")
        return jsonify({'projects': projects}), 200
        
    except Exception as e:
        logger.error(f"Get projects error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects', methods=['POST'])
@token_required
def create_project(current_user):
    """Create a new project (nonprofit only)"""
    try:
        if current_user['role'] != 'nonprofit':
            return jsonify({'message': 'Only nonprofits can create projects'}), 403
        
        data = request.get_json()
        logger.debug(f"Project creation requested by: {current_user['email']}")
        
        # Validate required fields
        if not data.get('title') or not data.get('description'):
            return jsonify({'message': 'Title and description are required'}), 400
        
        # Parse deadline if provided
        deadline = None
        if data.get('deadline'):
            try:
                deadline = datetime.fromisoformat(data['deadline'].replace('Z', '+00:00'))
            except ValueError:
                return jsonify({'message': 'Invalid deadline format'}), 400
        
        project_id = project_model.create_project(
            title=data['title'],
            description=data['description'],
            nonprofit_id=str(current_user['_id']),
            requirements=data.get('requirements', []),
            deadline=deadline
        )
        
        logger.debug(f"Project created successfully: {project_id}")
        return jsonify({'message': 'Project created successfully', 'project_id': project_id}), 201
        
    except Exception as e:
        logger.error(f"Create project error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects/<project_id>/assign', methods=['POST'])
@token_required
def assign_to_project(current_user, project_id):
    """Assign student to project"""
    try:
        if current_user['role'] not in ['student', 'scholar']:
            return jsonify({'message': 'Only students and scholars can join projects'}), 403
        
        logger.debug(f"Project assignment requested by: {current_user['email']} for project: {project_id}")
        
        # Check if project exists
        project = project_model.find_by_id(project_id)
        if not project:
            return jsonify({'message': 'Project not found'}), 404
        
        # Check if project is open
        if project['status'] != 'open':
            return jsonify({'message': 'Project is not open for assignment'}), 400
        
        # Assign student to project
        result = project_model.assign_student(project_id, str(current_user['_id']))
        
        if result.modified_count > 0:
            logger.debug(f"Student assigned to project successfully")
            return jsonify({'message': 'Successfully assigned to project'}), 200
        else:
            return jsonify({'message': 'Failed to assign to project'}), 500
        
    except Exception as e:
        logger.error(f"Assign to project error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects/<project_id>/messages', methods=['GET'])
@token_required
def get_project_messages(current_user, project_id):
    """Get messages for a project"""
    try:
        logger.debug(f"Messages requested for project: {project_id} by user: {current_user['email']}")
        
        messages = message_model.find_by_project(project_id)
        
        # Convert ObjectId to string and format timestamps
        for message in messages:
            message['_id'] = str(message['_id'])
            message['project_id'] = str(message['project_id'])
            message['sender_id'] = str(message['sender_id'])
            message['timestamp'] = message['timestamp'].isoformat()
        
        logger.debug(f"Returning {len(messages)} messages")
        return jsonify({'messages': messages}), 200
        
    except Exception as e:
        logger.error(f"Get project messages error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects/<project_id>/messages', methods=['POST'])
@token_required
def send_message(current_user, project_id):
    """Send a message to a project"""
    try:
        data = request.get_json()
        logger.debug(f"Message sent to project: {project_id} by user: {current_user['email']}")
        
        if not data.get('content'):
            return jsonify({'message': 'Content is required'}), 400
        
        message_id = message_model.create_message(
            project_id=project_id,
            sender_id=str(current_user['_id']),
            content=data['content']
        )
        
        logger.debug(f"Message sent successfully: {message_id}")
        return jsonify({'message': 'Message sent successfully', 'message_id': message_id}), 201
        
    except Exception as e:
        logger.error(f"Send message error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

# Demo accounts creation endpoint (for development/demo purposes)
@app.route('/api/demo/create-accounts', methods=['POST'])
def create_demo_accounts():
    """Create demo accounts for testing"""
    try:
        logger.debug("Creating demo accounts")
        
        demo_accounts = [
            {
                'email': 'student@demo.com',
                'password': 'demo123',
                'first_name': 'Demo',
                'last_name': 'Student',
                'role': 'student'
            },
            {
                'email': 'scholar@demo.com',
                'password': 'demo123',
                'first_name': 'Demo',
                'last_name': 'Scholar',
                'role': 'scholar'
            },
            {
                'email': 'nonprofit@demo.com',
                'password': 'demo123',
                'first_name': 'Demo',
                'last_name': 'Nonprofit',
                'role': 'nonprofit'
            },
            {
                'email': 'admin@demo.com',
                'password': 'demo123',
                'first_name': 'Demo',
                'last_name': 'Admin',
                'role': 'admin'
            }
        ]
        
        created_accounts = []
        for account in demo_accounts:
            # Check if account already exists
            existing_user = user_model.find_by_email(account['email'])
            if not existing_user:
                user_id = user_model.create_user(**account)
                created_accounts.append({
                    'email': account['email'],
                    'role': account['role'],
                    'user_id': user_id
                })
        
        logger.debug(f"Created {len(created_accounts)} demo accounts")
        return jsonify({
            'message': f'Created {len(created_accounts)} demo accounts',
            'accounts': created_accounts
        }), 201
        
    except Exception as e:
        logger.error(f"Create demo accounts error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

if __name__ == '__main__':
    logger.info("Starting Solution Scholars API server")
    app.run(host='0.0.0.0', port=5002, debug=True)


# Progress tracking endpoints
@app.route('/api/projects/<project_id>/milestones', methods=['GET'])
@token_required
def get_milestones(current_user, project_id):
    """Get milestones for a project"""
    try:
        logger.debug(f"Milestones requested for project: {project_id} by user: {current_user['email']}")
        
        milestones = milestone_model.find_by_project(project_id)
        
        # Convert ObjectId to string and format timestamps
        for milestone in milestones:
            milestone['_id'] = str(milestone['_id'])
            milestone['project_id'] = str(milestone['project_id'])
            if milestone.get('created_at'):
                milestone['created_at'] = milestone['created_at'].isoformat()
            if milestone.get('updated_at'):
                milestone['updated_at'] = milestone['updated_at'].isoformat()
            if milestone.get('deadline'):
                milestone['deadline'] = milestone['deadline'].isoformat()
        
        return jsonify({'milestones': milestones}), 200
        
    except Exception as e:
        logger.error(f"Get milestones error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects/<project_id>/milestones', methods=['POST'])
@token_required
def create_milestone(current_user, project_id):
    """Create a milestone for a project"""
    try:
        data = request.get_json()
        logger.debug(f"Milestone creation requested for project: {project_id} by user: {current_user['email']}")
        
        if not data.get('title') or not data.get('description'):
            return jsonify({'message': 'Title and description are required'}), 400
        
        # Parse deadline
        deadline = None
        if data.get('deadline'):
            try:
                deadline = datetime.fromisoformat(data['deadline'].replace('Z', '+00:00'))
            except ValueError:
                return jsonify({'message': 'Invalid deadline format'}), 400
        
        milestone_id = milestone_model.create_milestone(
            project_id=project_id,
            title=data['title'],
            description=data['description'],
            deadline=deadline
        )
        
        return jsonify({'message': 'Milestone created successfully', 'milestone_id': milestone_id}), 201
        
    except Exception as e:
        logger.error(f"Create milestone error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects/<project_id>/progress-reports', methods=['GET'])
@token_required
def get_progress_reports(current_user, project_id):
    """Get progress reports for a project"""
    try:
        logger.debug(f"Progress reports requested for project: {project_id} by user: {current_user['email']}")
        
        reports = progress_report_model.find_by_project(project_id)
        
        # Convert ObjectId to string and format timestamps
        for report in reports:
            report['_id'] = str(report['_id'])
            report['project_id'] = str(report['project_id'])
            report['student_id'] = str(report['student_id'])
            if report.get('milestone_id'):
                report['milestone_id'] = str(report['milestone_id'])
            if report.get('created_at'):
                report['created_at'] = report['created_at'].isoformat()
        
        return jsonify({'progress_reports': reports}), 200
        
    except Exception as e:
        logger.error(f"Get progress reports error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects/<project_id>/progress-reports', methods=['POST'])
@token_required
def create_progress_report(current_user, project_id):
    """Create a progress report for a project"""
    try:
        if current_user['role'] not in ['student', 'scholar']:
            return jsonify({'message': 'Only students and scholars can create progress reports'}), 403
        
        data = request.get_json()
        logger.debug(f"Progress report creation requested for project: {project_id} by user: {current_user['email']}")
        
        if not data.get('content'):
            return jsonify({'message': 'Content is required'}), 400
        
        report_id = progress_report_model.create_report(
            project_id=project_id,
            student_id=str(current_user['_id']),
            content=data['content'],
            milestone_id=data.get('milestone_id')
        )
        
        return jsonify({'message': 'Progress report created successfully', 'report_id': report_id}), 201
        
    except Exception as e:
        logger.error(f"Create progress report error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

# Resource management endpoints
@app.route('/api/resources', methods=['GET'])
@token_required
def get_resources(current_user):
    """Get all resources or search resources"""
    try:
        query = request.args.get('search')
        logger.debug(f"Resources requested by user: {current_user['email']}, search: {query}")
        
        if query:
            resources = resource_model.search_resources(query)
        else:
            resources = resource_model.find_all()
        
        # Convert ObjectId to string and format timestamps
        for resource in resources:
            resource['_id'] = str(resource['_id'])
            resource['uploaded_by'] = str(resource['uploaded_by'])
            if resource.get('project_id'):
                resource['project_id'] = str(resource['project_id'])
            if resource.get('created_at'):
                resource['created_at'] = resource['created_at'].isoformat()
        
        return jsonify({'resources': resources}), 200
        
    except Exception as e:
        logger.error(f"Get resources error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/resources', methods=['POST'])
@token_required
def create_resource(current_user):
    """Create a new resource"""
    try:
        data = request.get_json()
        logger.debug(f"Resource creation requested by user: {current_user['email']}")
        
        if not data.get('title') or not data.get('description') or not data.get('file_path'):
            return jsonify({'message': 'Title, description, and file_path are required'}), 400
        
        resource_id = resource_model.create_resource(
            title=data['title'],
            description=data['description'],
            file_path=data['file_path'],
            uploaded_by=str(current_user['_id']),
            project_id=data.get('project_id')
        )
        
        return jsonify({'message': 'Resource created successfully', 'resource_id': resource_id}), 201
        
    except Exception as e:
        logger.error(f"Create resource error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/projects/<project_id>/resources', methods=['GET'])
@token_required
def get_project_resources(current_user, project_id):
    """Get resources for a specific project"""
    try:
        logger.debug(f"Project resources requested for project: {project_id} by user: {current_user['email']}")
        
        resources = resource_model.find_by_project(project_id)
        
        # Convert ObjectId to string and format timestamps
        for resource in resources:
            resource['_id'] = str(resource['_id'])
            resource['uploaded_by'] = str(resource['uploaded_by'])
            resource['project_id'] = str(resource['project_id'])
            if resource.get('created_at'):
                resource['created_at'] = resource['created_at'].isoformat()
        
        return jsonify({'resources': resources}), 200
        
    except Exception as e:
        logger.error(f"Get project resources error: {str(e)}")
        return jsonify({'message': 'Internal server error'}), 500

