from app import db
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import uuid

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    company = db.Column(db.String(200))
    password_hash = db.Column(db.String(256))
    is_premium = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    assessments = db.relationship('Assessment', backref='user', lazy=True)
    batches = db.relationship('BatchProcessing', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Assessment(db.Model):
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # Nullable for anonymous assessments
    job_filename = db.Column(db.String(255), nullable=False)
    resume_filename = db.Column(db.String(255), nullable=False)
    linkedin_url = db.Column(db.String(500))  # LinkedIn profile URL
    candidate_name = db.Column(db.String(200))
    position_title = db.Column(db.String(200))
    company_name = db.Column(db.String(200))  # Company hiring for the role
    linkedin_sections_extracted = db.Column(db.JSON)  # Track which LinkedIn sections were extracted
    
    # AI Analysis Results
    dimensions = db.Column(db.JSON)  # List of dimension names and weights
    scores = db.Column(db.JSON)      # Radar chart scores
    insights = db.Column(db.Text)    # AI insights
    career_label = db.Column(db.String(100))
    fit_score = db.Column(db.Integer)  # 0-100
    weather_icon = db.Column(db.String(10))
    value_timeline = db.Column(db.JSON)  # Years 1, 3, 5, 10
    improvement_suggestions = db.Column(db.Text)  # Detailed feedback
    coaching_recommendations = db.Column(db.JSON)  # AI coaching recommendations
    
    # Metadata
    is_public = db.Column(db.Boolean, default=True)  # For sharing
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'job_filename': self.job_filename,
            'resume_filename': self.resume_filename,
            'candidate_name': self.candidate_name,
            'position_title': self.position_title,
            'dimensions': self.dimensions,
            'scores': self.scores,
            'insights': self.insights,
            'career_label': self.career_label,
            'fit_score': self.fit_score,
            'weather_icon': self.weather_icon,
            'value_timeline': self.value_timeline,
            'improvement_suggestions': self.improvement_suggestions,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class BatchProcessing(db.Model):
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    job_description_file = db.Column(db.String(255), nullable=False)
    batch_name = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(50), default='processing')  # processing, completed, failed
    total_candidates = db.Column(db.Integer, default=0)
    processed_candidates = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    # Relationships
    batch_assessments = db.relationship('BatchAssessment', backref='batch', lazy=True, cascade='all, delete-orphan')

class BatchAssessment(db.Model):
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id = db.Column(db.String(36), db.ForeignKey('batch_processing.id'), nullable=False)
    assessment_id = db.Column(db.String(36), db.ForeignKey('assessment.id'), nullable=False)
    candidate_rank = db.Column(db.Integer)  # Ranking within batch
    
    # Relationships
    assessment = db.relationship('Assessment', backref='batch_assessments')

class Feedback(db.Model):
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # Nullable for anonymous feedback
    name = db.Column(db.String(100))  # For anonymous users
    email = db.Column(db.String(120))  # For anonymous users
    feedback_type = db.Column(db.String(50), nullable=False)  # 'bug', 'feature_request', 'general', 'improvement'
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), default='medium')  # 'low', 'medium', 'high', 'urgent'
    status = db.Column(db.String(20), default='new')  # 'new', 'in_progress', 'completed', 'closed'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='feedback_submissions', foreign_keys=[user_id])
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_name': self.user.name if self.user else self.name,
            'user_email': self.user.email if self.user else self.email,
            'feedback_type': self.feedback_type,
            'subject': self.subject,
            'message': self.message,
            'priority': self.priority,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
