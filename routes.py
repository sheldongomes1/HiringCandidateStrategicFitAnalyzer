import os
import logging
from flask import render_template, request, jsonify, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from app import app, db
from models import User, Assessment, BatchProcessing, BatchAssessment, Feedback
from file_handler import extract_text_from_file
from openai_service import analyze_candidate_fit
from analytics_service import AnalyticsService

# Initialize system analytics service
system_analytics = AnalyticsService()

ALLOWED_EXTENSIONS = {'txt', 'pdf'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Authentication routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        remember = bool(request.form.get('remember'))
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            login_user(user, remember=remember)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('dashboard'))
        
        flash('Invalid email or password.', 'error')
    
    return render_template('auth/login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        company = request.form.get('company', '')
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Validation
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('auth/register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
            return render_template('auth/register.html')
        
        # Create new user
        user = User(
            name=name,
            email=email,
            company=company
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        flash('Registration successful! Welcome to Strategic Fit Canvas!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('auth/register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    # Get user's recent assessments
    recent_assessments = Assessment.query.filter_by(user_id=current_user.id)\
        .order_by(Assessment.created_at.desc()).limit(10).all()
    
    # Get batch processing jobs
    batch_jobs = BatchProcessing.query.filter_by(user_id=current_user.id)\
        .order_by(BatchProcessing.created_at.desc()).limit(5).all()
    
    # Calculate stats
    total_assessments = Assessment.query.filter_by(user_id=current_user.id).count()
    avg_fit_score = db.session.query(db.func.avg(Assessment.fit_score))\
        .filter_by(user_id=current_user.id).scalar() or 0
    
    return render_template('dashboard.html', 
                         recent_assessments=recent_assessments,
                         batch_jobs=batch_jobs,
                         total_assessments=total_assessments,
                         avg_fit_score=round(avg_fit_score, 1))

@app.route('/book-call')
def book_call():
    return render_template('book_call.html')

# Batch processing routes
@app.route('/batch', methods=['GET', 'POST'])
@login_required
def batch_processing():
    if not current_user.is_premium:
        flash('Batch processing is a premium feature. Please upgrade your account.', 'info')
        return redirect(url_for('upgrade'))
    
    if request.method == 'POST':
        # Handle batch upload
        job_file = request.files.get('job_description')
        resume_files = request.files.getlist('resumes')
        batch_name = request.form.get('batch_name', 'Batch Processing')
        
        if not job_file or not resume_files:
            flash('Please provide a job description and at least one resume.', 'error')
            return redirect(url_for('batch_processing'))
        
        # Create batch processing record
        batch = BatchProcessing(
            user_id=current_user.id,
            job_description_file=secure_filename(job_file.filename or ''),
            batch_name=batch_name,
            total_candidates=len(resume_files)
        )
        db.session.add(batch)
        db.session.commit()
        
        # Process in background (simplified for demo)
        flash(f'Batch processing started for {len(resume_files)} candidates.', 'success')
        return redirect(url_for('batch_status', batch_id=batch.id))
    
    # Get user's batch processing history
    batches = BatchProcessing.query.filter_by(user_id=current_user.id)\
        .order_by(BatchProcessing.created_at.desc()).all()
    
    return render_template('batch_processing.html', batches=batches)

@app.route('/batch/<batch_id>')
@login_required
def batch_status(batch_id):
    batch = BatchProcessing.query.filter_by(id=batch_id, user_id=current_user.id).first_or_404()
    
    # Get batch assessments with rankings
    batch_assessments = db.session.query(BatchAssessment, Assessment)\
        .join(Assessment)\
        .filter(BatchAssessment.batch_id == batch_id)\
        .order_by(BatchAssessment.candidate_rank).all()
    
    return render_template('batch_status.html', batch=batch, batch_assessments=batch_assessments)

# Comparison and analytics routes
@app.route('/compare')
@login_required
def compare_candidates():
    assessment_ids = request.args.getlist('ids')
    if len(assessment_ids) < 2:
        flash('Please select at least 2 assessments to compare.', 'error')
        return redirect(url_for('dashboard'))
    
    assessments = Assessment.query.filter(
        Assessment.id.in_(assessment_ids),
        Assessment.user_id == current_user.id
    ).all()
    
    return render_template('compare.html', assessments=assessments)

@app.route('/analytics')
@login_required
def analytics():
    if not current_user.is_premium:
        flash('Analytics is a premium feature. Please upgrade your account.', 'info')
        return redirect(url_for('upgrade'))
    
    # Calculate analytics data
    assessments = Assessment.query.filter_by(user_id=current_user.id).all()
    
    # Analytics calculations
    total_assessments = len(assessments)
    avg_fit_score = sum(a.fit_score for a in assessments) / total_assessments if assessments else 0
    
    # Dimension analysis
    dimension_stats = {}
    for assessment in assessments:
        if assessment.dimensions and assessment.scores:
            for i, dimension in enumerate(assessment.dimensions):
                dim_name = dimension['name']
                if dim_name not in dimension_stats:
                    dimension_stats[dim_name] = []
                if i < len(assessment.scores):
                    dimension_stats[dim_name].append(assessment.scores[i])
    
    # Calculate averages
    dimension_averages = {
        name: sum(scores) / len(scores) if scores else 0
        for name, scores in dimension_stats.items()
    }
    
    return render_template('analytics.html', 
                         total_assessments=total_assessments,
                         avg_fit_score=round(avg_fit_score, 1),
                         dimension_averages=dimension_averages,
                         assessments=assessments[-10:])  # Recent 10

@app.route('/upgrade')
@login_required
def upgrade():
    return render_template('upgrade.html')

@app.route('/system-dashboard')
@login_required
def system_dashboard():
    """System analytics dashboard for admins"""
    if not current_user.is_premium:  # You can add admin check here
        flash('System dashboard is restricted to premium users.', 'error')
        return redirect(url_for('dashboard'))
    
    # Get comprehensive system analytics
    dashboard_data = system_analytics.get_dashboard_metrics()
    return render_template('system_dashboard.html', data=dashboard_data)

@app.route('/api/system/metrics')
@login_required
def api_system_metrics():
    """API endpoint for real-time system metrics"""
    if not current_user.is_premium:
        return jsonify({'error': 'Unauthorized'}), 403
    
    metrics = system_analytics.get_system_metrics()
    return jsonify(metrics)

@app.route('/api/system/live')
@login_required  
def api_live_metrics():
    """API endpoint for live system data"""
    if not current_user.is_premium:
        return jsonify({'error': 'Unauthorized'}), 403
    
    live_data = system_analytics.get_live_metrics()
    return jsonify(live_data)

# Feedback system routes
@app.route('/feedback', methods=['GET', 'POST'])
def feedback():
    if request.method == 'POST':
        # Get form data
        feedback_type = request.form.get('feedback_type', 'general')
        subject = request.form.get('subject', '')
        message = request.form.get('message', '')
        priority = request.form.get('priority', 'medium')
        
        # For anonymous users
        name = request.form.get('name', '')
        email = request.form.get('email', '')
        
        # Validation
        if not subject or not message:
            flash('Subject and message are required.', 'error')
            return render_template('feedback.html')
        
        if not current_user.is_authenticated and (not name or not email):
            flash('Name and email are required for anonymous feedback.', 'error')
            return render_template('feedback.html')
        
        # Create feedback record
        feedback_record = Feedback(
            user_id=current_user.id if current_user.is_authenticated else None,
            name=name if not current_user.is_authenticated else None,
            email=email if not current_user.is_authenticated else None,
            feedback_type=feedback_type,
            subject=subject,
            message=message,
            priority=priority
        )
        
        db.session.add(feedback_record)
        db.session.commit()
        
        flash('Thank you for your feedback! We appreciate your input and will review it shortly.', 'success')
        return redirect(url_for('feedback_success'))
    
    return render_template('feedback.html')

@app.route('/feedback/success')
def feedback_success():
    return render_template('feedback_success.html')

@app.route('/admin/feedback')
@login_required
def admin_feedback():
    # Simple admin check - you can enhance this with proper role-based access
    if not current_user.is_premium:  # Using premium as admin for now
        flash('Access denied.', 'error')
        return redirect(url_for('dashboard'))
    
    # Get all feedback with filters
    feedback_type = request.args.get('type', 'all')
    status = request.args.get('status', 'all')
    
    query = Feedback.query
    
    if feedback_type != 'all':
        query = query.filter_by(feedback_type=feedback_type)
    
    if status != 'all':
        query = query.filter_by(status=status)
    
    feedback_list = query.order_by(Feedback.created_at.desc()).all()
    
    return render_template('admin_feedback.html', 
                         feedback_list=feedback_list,
                         current_type=feedback_type,
                         current_status=status)

@app.route('/upload', methods=['POST'])
def upload_files():
    try:
        # Check if job description is present
        if 'job_description' not in request.files:
            flash('Job description file is required.', 'error')
            return redirect(url_for('index'))
        
        job_file = request.files['job_description']
        resume_file = request.files.get('resume')
        linkedin_url = request.form.get('linkedin_url', '').strip()
        
        # Check if job description is selected
        if job_file.filename == '':
            flash('Please select a job description file.', 'error')
            return redirect(url_for('index'))
        
        # Check if at least one source is provided
        has_resume = resume_file and resume_file.filename != ''
        has_linkedin = bool(linkedin_url)
        
        if not has_resume:
            flash('Resume file is required for analysis.', 'error')
            return redirect(url_for('index'))
        
        # Validate file types
        if not allowed_file(job_file.filename):
            flash('Only .txt and .pdf files are allowed for job description.', 'error')
            return redirect(url_for('index'))
        
        if has_resume and resume_file.filename and not allowed_file(resume_file.filename):
            flash('Only .txt and .pdf files are allowed for resume.', 'error')
            return redirect(url_for('index'))
        
        # Secure filenames
        job_filename = secure_filename(job_file.filename)
        resume_filename = secure_filename(resume_file.filename) if has_resume and resume_file.filename else None
        
        # Save files temporarily
        job_path = os.path.join(app.config['UPLOAD_FOLDER'], job_filename)
        resume_path = None
        if has_resume and resume_filename:
            resume_path = os.path.join(app.config['UPLOAD_FOLDER'], resume_filename)
        
        job_file.save(job_path)
        if has_resume and resume_file and resume_path:
            resume_file.save(resume_path)
        
        # Get additional form data
        candidate_name = request.form.get('candidate_name', '')
        position_title = request.form.get('position_title', '')
        
        # Extract text from files
        logging.info("Extracting text from uploaded files")
        job_text = extract_text_from_file(job_path)
        resume_text = ""
        
        if has_resume and resume_path:
            resume_text = extract_text_from_file(resume_path)
            if not resume_text:
                flash('Could not extract text from resume file. Please check file format.', 'error')
                return redirect(url_for('index'))
        
        if not job_text:
            flash('Could not extract text from job description. Please check file format.', 'error')
            return redirect(url_for('index'))
        
        # Get LinkedIn profile data if URL provided
        linkedin_data = None
        if linkedin_url:
            from linkedin_scraper import extract_linkedin_profile_info
            linkedin_data = extract_linkedin_profile_info(linkedin_url)
            
            # Check if LinkedIn data is insufficient and show popup message
            if (linkedin_data and 
                linkedin_data.get('data_source') in ['linkedin_insufficient', 'linkedin_error']):
                
                flash_message = linkedin_data.get('message', 
                    'Insufficient information available in the LinkedIn profile. Please supplement with a resume for better analysis.')
                flash(flash_message, 'warning')
                
                # If only LinkedIn was provided and it's insufficient, redirect back
                if not has_resume:
                    return redirect(url_for('index'))
        
        # Extract candidate name from LinkedIn if not provided
        if linkedin_data and not candidate_name:
            candidate_name = linkedin_data.get('name', '')
            
        # Extract position and company from job description if not provided
        company_name = ""
        if not position_title and job_text:
            # Enhanced extraction of job title/role and company from job description
            import re
            
            # Extract company name first
            company_patterns = [
                r'(?i)(?:at|join|work\s+at|company:)\s+([A-Z][a-zA-Z\s&,.-]+?)(?:\s*[-–|,]\s*|\n|$)',
                r'(?i)([A-Z][a-zA-Z\s&,.-]+?)\s+is\s+(?:hiring|looking|seeking)',
                r'(?i)about\s+([A-Z][a-zA-Z\s&,.-]+?)(?:\s*[-–|:]\s*|\n)',
                r'^([A-Z][a-zA-Z\s&,.-]+?)(?:\s*[-–|]\s*|\n)',  # First line company
            ]
            
            for pattern in company_patterns:
                match = re.search(pattern, job_text[:800])
                if match:
                    extracted_company = match.group(1).strip()
                    # Clean up and validate
                    extracted_company = re.sub(r'\s*[-–|]\s*.*$', '', extracted_company)
                    if len(extracted_company) > 2 and len(extracted_company) < 50:
                        company_name = extracted_company
                        break
            
            # Extract position title
            position_patterns = [
                # Direct patterns
                r'(?i)(?:position|role|job\s+title):\s*(.+?)(?:\n|at|$)',
                r'(?i)hiring\s+(?:a|an)?\s*(.+?)(?:\s+at|\s+for|\n|$)',
                r'(?i)we\s+are\s+looking\s+for\s+(?:a|an)?\s*(.+?)(?:\s+at|\s+for|\s+to|\n|$)',
                r'(?i)seeking\s+(?:a|an)?\s*(.+?)(?:\s+at|\s+for|\s+to|\n|$)',
                r'(?i)join\s+us\s+as\s+(?:a|an)?\s*(.+?)(?:\s+at|\s+for|\n|$)',
                # Title at company patterns  
                r'(?i)(.+?)\s+at\s+[A-Z][a-zA-Z\s&,.-]+',
                # First line often contains the title
                r'^([A-Z][a-zA-Z\s-]+?)(?:\s*[-–|]\s*|\n)',
            ]
            
            for pattern in position_patterns:
                match = re.search(pattern, job_text[:500])  # Search first 500 chars
                if match:
                    extracted_title = match.group(1).strip()
                    # Clean up common suffixes
                    extracted_title = re.sub(r'\s*[-–|]\s*.*$', '', extracted_title)
                    extracted_title = re.sub(r'\s+at\s+.*$', '', extracted_title, flags=re.IGNORECASE)
                    
                    if len(extracted_title) > 5 and len(extracted_title) < 80:  # Reasonable title length
                        position_title = extracted_title
                        break
        
        # Prepare LinkedIn sections tracking
        linkedin_sections = {}
        if linkedin_data:
            linkedin_sections = {
                'name': bool(linkedin_data.get('name')),
                'headline': bool(linkedin_data.get('headline')),
                'about': bool(linkedin_data.get('about')),
                'experience': bool(linkedin_data.get('experience')),
                'education': bool(linkedin_data.get('education')),
                'skills': bool(linkedin_data.get('skills')),
                'certifications': bool(linkedin_data.get('certifications')),
                'recent_activity': bool(linkedin_data.get('recent_activity')),
                'recommendations': bool(linkedin_data.get('recommendations')),
                'data_source': linkedin_data.get('data_source', 'unknown')
            }
        
        # Analyze with OpenAI (include LinkedIn data if available)
        logging.info("Starting AI analysis")
        analysis_result = analyze_candidate_fit(job_text, resume_text, linkedin_data, candidate_name, position_title)
        
        # Create assessment record
        assessment = Assessment(
            user_id=current_user.id if current_user.is_authenticated else None,
            job_filename=job_filename,
            resume_filename=resume_filename,
            linkedin_url=linkedin_url if linkedin_url else None,
            candidate_name=candidate_name,
            position_title=position_title,
            company_name=company_name if company_name else None,
            linkedin_sections_extracted=linkedin_sections if linkedin_sections else None,
            dimensions=analysis_result['dimensions'],
            scores=analysis_result['scores'],
            insights=analysis_result['insights'],
            career_label=analysis_result['career_label'],
            fit_score=analysis_result['fit_score'],
            weather_icon=analysis_result['weather_icon'],
            value_timeline=analysis_result['value_timeline'],
            improvement_suggestions=analysis_result.get('improvement_suggestions', ''),
            coaching_recommendations=analysis_result.get('coaching_recommendations', {})
        )
        
        db.session.add(assessment)
        db.session.commit()
        
        # Clean up temporary files
        try:
            os.remove(job_path)
            if resume_path:
                os.remove(resume_path)
        except OSError:
            pass
        
        return redirect(url_for('view_analysis', assessment_id=assessment.id))
        
    except Exception as e:
        logging.error(f"Error processing upload: {str(e)}")
        flash('An error occurred while processing your files. Please try again.', 'error')
        return redirect(url_for('index'))

@app.route('/analysis/<assessment_id>')
def view_analysis(assessment_id):
    assessment = Assessment.query.get_or_404(assessment_id)
    return render_template('analysis.html', assessment=assessment)

@app.route('/api/analysis/<assessment_id>')
def api_analysis(assessment_id):
    assessment = Assessment.query.get_or_404(assessment_id)
    return jsonify(assessment.to_dict())

@app.errorhandler(413)
def too_large(e):
    flash('File too large. Maximum size is 16MB.', 'error')
    return redirect(url_for('index'))

@app.errorhandler(404)
def not_found(e):
    return render_template('index.html'), 404
