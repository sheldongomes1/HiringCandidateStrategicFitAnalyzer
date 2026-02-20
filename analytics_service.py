import os
import json
import psutil
from datetime import datetime, timedelta
from collections import defaultdict
from app import db
from models import Assessment, User
from sqlalchemy import func, and_

class AnalyticsService:
    def __init__(self):
        self.visits_log = defaultdict(int)
        self.session_data = {}
    
    def log_visit(self, ip_address, user_agent, page, user_id=None):
        """Log a page visit"""
        visit_data = {
            'timestamp': datetime.utcnow(),
            'ip_address': ip_address,
            'user_agent': user_agent,
            'page': page,
            'user_id': user_id
        }
        
        # Store in session for real-time tracking
        today = datetime.utcnow().strftime('%Y-%m-%d')
        self.visits_log[today] += 1
        
        return visit_data
    
    def get_dashboard_metrics(self):
        """Get comprehensive analytics dashboard data"""
        now = datetime.utcnow()
        today = now.date()
        yesterday = today - timedelta(days=1)
        last_7_days = today - timedelta(days=7)
        last_30_days = today - timedelta(days=30)
        
        # Assessment metrics
        total_assessments = Assessment.query.count()
        assessments_today = Assessment.query.filter(
            func.date(Assessment.created_at) == today
        ).count()
        assessments_yesterday = Assessment.query.filter(
            func.date(Assessment.created_at) == yesterday
        ).count()
        assessments_7_days = Assessment.query.filter(
            Assessment.created_at >= last_7_days
        ).count()
        assessments_30_days = Assessment.query.filter(
            Assessment.created_at >= last_30_days
        ).count()
        
        # User metrics
        total_users = User.query.count()
        users_today = User.query.filter(
            func.date(User.created_at) == today
        ).count()
        users_7_days = User.query.filter(
            User.created_at >= last_7_days
        ).count()
        users_30_days = User.query.filter(
            User.created_at >= last_30_days
        ).count()
        
        # System metrics
        system_metrics = self.get_system_metrics()
        
        # Assessment trends (last 30 days)
        assessment_trends = []
        for i in range(30):
            date = today - timedelta(days=i)
            count = Assessment.query.filter(
                func.date(Assessment.created_at) == date
            ).count()
            assessment_trends.append({
                'date': date.strftime('%Y-%m-%d'),
                'count': count
            })
        assessment_trends.reverse()
        
        # Top companies and positions
        top_companies = db.session.query(
            Assessment.company_name,
            func.count(Assessment.id).label('count')
        ).filter(
            Assessment.company_name.isnot(None),
            Assessment.company_name != ''
        ).group_by(Assessment.company_name).order_by(
            func.count(Assessment.id).desc()
        ).limit(10).all()
        
        top_positions = db.session.query(
            Assessment.position_title,
            func.count(Assessment.id).label('count')
        ).filter(
            Assessment.position_title.isnot(None),
            Assessment.position_title != ''
        ).group_by(Assessment.position_title).order_by(
            func.count(Assessment.id).desc()
        ).limit(10).all()
        
        # Fit score distribution
        fit_score_ranges = {
            '90-100': Assessment.query.filter(and_(Assessment.fit_score >= 90, Assessment.fit_score <= 100)).count(),
            '80-89': Assessment.query.filter(and_(Assessment.fit_score >= 80, Assessment.fit_score < 90)).count(),
            '70-79': Assessment.query.filter(and_(Assessment.fit_score >= 70, Assessment.fit_score < 80)).count(),
            '60-69': Assessment.query.filter(and_(Assessment.fit_score >= 60, Assessment.fit_score < 70)).count(),
            '50-59': Assessment.query.filter(and_(Assessment.fit_score >= 50, Assessment.fit_score < 60)).count(),
            '0-49': Assessment.query.filter(Assessment.fit_score < 50).count(),
        }
        
        return {
            'assessments': {
                'total': total_assessments,
                'today': assessments_today,
                'yesterday': assessments_yesterday,
                'last_7_days': assessments_7_days,
                'last_30_days': assessments_30_days,
                'growth_today': self.calculate_growth(assessments_today, assessments_yesterday),
                'trends': assessment_trends
            },
            'users': {
                'total': total_users,
                'today': users_today,
                'last_7_days': users_7_days,
                'last_30_days': users_30_days,
                'growth_7_days': self.calculate_growth(users_7_days, users_30_days - users_7_days)
            },
            'system': system_metrics,
            'top_companies': [{'name': company, 'count': count} for company, count in top_companies],
            'top_positions': [{'title': position, 'count': count} for position, count in top_positions],
            'fit_score_distribution': fit_score_ranges,
            'daily_visits': dict(self.visits_log)
        }
    
    def get_system_metrics(self):
        """Get current system performance metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used = round(memory.used / (1024**3), 2)  # GB
            memory_total = round(memory.total / (1024**3), 2)  # GB
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = round((disk.used / disk.total) * 100, 2)
            disk_used = round(disk.used / (1024**3), 2)  # GB
            disk_total = round(disk.total / (1024**3), 2)  # GB
            
            # Network I/O (if available)
            try:
                network = psutil.net_io_counters()
                network_sent = round(network.bytes_sent / (1024**2), 2)  # MB
                network_recv = round(network.bytes_recv / (1024**2), 2)  # MB
            except:
                network_sent = 0
                network_recv = 0
            
            return {
                'cpu': {
                    'percent': cpu_percent,
                    'status': 'high' if cpu_percent > 80 else 'medium' if cpu_percent > 60 else 'normal'
                },
                'memory': {
                    'percent': memory_percent,
                    'used_gb': memory_used,
                    'total_gb': memory_total,
                    'status': 'high' if memory_percent > 85 else 'medium' if memory_percent > 70 else 'normal'
                },
                'disk': {
                    'percent': disk_percent,
                    'used_gb': disk_used,
                    'total_gb': disk_total,
                    'status': 'high' if disk_percent > 90 else 'medium' if disk_percent > 75 else 'normal'
                },
                'network': {
                    'sent_mb': network_sent,
                    'received_mb': network_recv
                },
                'timestamp': datetime.utcnow().isoformat()
            }
        except Exception as e:
            return {
                'error': f'Unable to retrieve system metrics: {str(e)}',
                'timestamp': datetime.utcnow().isoformat()
            }
    
    def calculate_growth(self, current, previous):
        """Calculate percentage growth"""
        if previous == 0:
            return 100 if current > 0 else 0
        return round(((current - previous) / previous) * 100, 1)
    
    def get_live_metrics(self):
        """Get real-time metrics for live dashboard"""
        return {
            'system': self.get_system_metrics(),
            'active_sessions': len(self.session_data),
            'recent_assessments': Assessment.query.filter(
                Assessment.created_at >= datetime.utcnow() - timedelta(minutes=30)
            ).count(),
            'timestamp': datetime.utcnow().isoformat()
        }

# Global analytics instance
analytics = AnalyticsService()