from flask import Flask
from .config import Config
from .models import db

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    # Register blueprints
    from .routes.auth import auth_bp
    from .routes.dashboard import dashboard_bp
    from .routes.attendance import attendance_bp
    from .routes.timetable import timetable_bp
    from .routes.lms import lms_bp
    from .routes.assignments import assignments_bp
    from .routes.exams import exams_bp
    from .routes.fees import fees_bp
    from .routes.complaints import complaints_bp
    from .routes.messages import messages_bp
    from .routes.admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(timetable_bp)
    app.register_blueprint(lms_bp)
    app.register_blueprint(assignments_bp)
    app.register_blueprint(exams_bp)
    app.register_blueprint(fees_bp)
    app.register_blueprint(complaints_bp)
    app.register_blueprint(messages_bp)
    app.register_blueprint(admin_bp)

    @app.before_first_request
    def create_tables():
        db.create_all()

    return app
