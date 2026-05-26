import os
from flask import Flask, render_template, redirect, url_for, flash, session, g
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

from database import init_db, query_db, insert_db, update_db

# Import blueprints
from routes.auth import auth_bp
from routes.farmer import farmer_bp
from routes.buyer import buyer_bp
from routes.supplier import supplier_bp

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'chicken-advisory-secret-key-2024')
    app.config['DEBUG'] = True
    
    # Initialize database
    init_db()
    
    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(farmer_bp, url_prefix='/farmer')
    app.register_blueprint(buyer_bp, url_prefix='/buyer')
    app.register_blueprint(supplier_bp, url_prefix='/supplier')
    
    @app.before_request
    def load_logged_in_user():
        """Load logged in user from session"""
        user_id = session.get('user_id')
        
        if user_id is None:
            g.user = None
        else:
            g.user = query_db(
                'SELECT * FROM users WHERE id = ?', 
                [user_id], 
                one=True
            )
    
    @app.context_processor
    def inject_user():
        """Inject user and notification count into all templates"""
        unread_count = 0
        if g.user:
            unread_count = query_db(
                'SELECT COUNT(*) as count FROM notifications WHERE user_id = ? AND is_read = 0',
                [g.user['id']],
                one=True
            )['count']
        
        return dict(user=g.user, unread_notifications=unread_count)
    
    # Main routes
    @app.route('/')
    def landing():
        """Landing page"""
        return render_template('landing.html')
    
    @app.route('/dashboard')
    def dashboard():
        """Main dashboard redirect based on user role"""
        if not g.user:
            flash('Please log in to access dashboard', 'info')
            return redirect(url_for('auth.login'))
        
        if g.user['role'] == 'farmer':
            return redirect(url_for('farmer.dashboard'))
        elif g.user['role'] == 'buyer':
            return redirect(url_for('buyer.dashboard'))
        elif g.user['role'] == 'supplier':
            return redirect(url_for('supplier.dashboard'))
        elif g.user['role'] == 'admin':
            return redirect(url_for('admin.dashboard'))
        else:
            flash('Invalid user role', 'danger')
            return redirect(url_for('auth.logout'))
    
    @app.route('/storefront')
    def storefront():
        """Public storefront showing available products"""
        products = query_db('''
            SELECT sp.*, u.full_name as supplier_name, u.location, u.phone
            FROM supplier_products sp
            JOIN users u ON sp.supplier_id = u.id
            WHERE sp.quantity_available > 0
            ORDER BY sp.created_at DESC
        ''')
        
        # Convert Row objects to JSON-serializable format
        products_list = []
        for product in products:
            if hasattr(product, '_asdict'):
                product_dict = product._asdict()
                # Ensure numeric fields are properly typed
                product_dict['quantity_available'] = int(product_dict['quantity_available'])
                product_dict['price_per_unit'] = float(product_dict['price_per_unit'])
                products_list.append(product_dict)
            else:
                # Fallback - map fields correctly based on actual query order
                products_list.append({
                    'id': product[0],
                    'supplier_id': product[1],
                    'product_name': product[2],
                    'category': product[3],
                    'unit': product[4],
                    'price_per_unit': float(product[5]),
                    'quantity_available': int(product[6]),
                    'description': product[7],
                    'created_at': str(product[8]),
                    'supplier_name': product[9],
                    'location': product[10],
                    'phone': product[11]
                })
        
        return render_template('shared/storefront.html', products=products_list, int=int)
    
    @app.route('/suppliers')
    def suppliers_list():
        """Public list of suppliers"""
        suppliers = query_db('''
            SELECT id, full_name, location, phone, created_at
            FROM users
            WHERE role = 'supplier'
            ORDER BY full_name
        ''')
        
        # Convert Row objects to dictionaries for JSON serialization
        suppliers_list = [dict(supplier) for supplier in suppliers]
        
        return render_template('shared/suppliers_list.html', suppliers=suppliers_list)
    
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return render_template('errors/500.html'), 500
    
    return app

# Create app instance
app = create_app()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
