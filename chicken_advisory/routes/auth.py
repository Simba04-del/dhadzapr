from flask import Blueprint, render_template, redirect, url_for, flash, request, session, g
from werkzeug.security import generate_password_hash, check_password_hash
from database import query_db, insert_db, update_db
from functools import wraps

auth_bp = Blueprint('auth', __name__)

# Decorators
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not g.user or g.user['role'] != role:
                flash('Access denied', 'danger')
                return redirect(url_for('auth.login'))
            return f(*args, **kwargs)
        return decorated


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email or not password:
            flash('Please fill in all fields', 'danger')
            return render_template('auth/login.html')
        
        user = query_db(
            'SELECT * FROM users WHERE email = ?', 
            [email], 
            one=True
        )
        
        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            flash(f'Welcome back, {user["full_name"]}!', 'success')
            
            # Redirect based on role
            if user['role'] == 'farmer':
                return redirect(url_for('farmer.dashboard'))
            elif user['role'] == 'buyer':
                return redirect(url_for('buyer.dashboard'))
            elif user['role'] == 'supplier':
                return redirect(url_for('supplier.dashboard'))
            elif user['role'] == 'admin':
                return redirect(url_for('admin.dashboard'))
            else:
                return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'danger')
    
    return render_template('auth/login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page"""
    errors = {}
    
    if request.method == 'POST':
        # Get form data
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        role = request.form.get('role', '')
        phone = request.form.get('phone', '').strip()
        location = request.form.get('location', '')
        capital = request.form.get('capital', '0')
        
        # Validation
        if not full_name:
            errors['full_name'] = 'Full name is required'
        
        if not email:
            errors['email'] = 'Email is required'
        elif '@' not in email or '.' not in email:
            errors['email'] = 'Please enter a valid email address'
        
        if not password:
            errors['password'] = 'Password is required'
        elif len(password) < 8:
            errors['password'] = 'Password must be at least 8 characters long'
        
        if not confirm_password:
            errors['confirm_password'] = 'Please confirm your password'
        elif password != confirm_password:
            errors['confirm_password'] = 'Passwords do not match'
        
        if not role:
            errors['role'] = 'Please select an account type'
        
        if role == 'farmer' and not location:
            errors['location'] = 'Location is required for farmers'
        
        # Check if email already exists
        if email and '@' in email and '.' in email:
            existing_user = query_db(
                'SELECT id FROM users WHERE email = ?', 
                [email], 
                one=True
            )
            
            if existing_user:
                errors['email'] = 'Email already registered'
        
        # If no errors, proceed with registration
        if not errors:
            # Process capital and location for farmers only
            if role == 'farmer':
                try:
                    capital = float(capital) if capital else 0
                except ValueError:
                    capital = 0
                # Location is required for farmers
                user_location = location if location else None
            else:
                capital = 0
                # Location is optional for non-farmers
                user_location = None
            
            # Insert new user
            password_hash = generate_password_hash(password)
            
            user_id = insert_db('''
                INSERT INTO users (role, full_name, email, password_hash, phone, location, capital)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', [role, full_name, email, password_hash, phone, user_location, capital])
            
            if user_id:
                # Set session and redirect
                session['user_id'] = user_id
                flash(f'Welcome, {full_name}. Your account has been created.', 'success')
                
                # Redirect based on role
                if role == 'farmer':
                    return redirect(url_for('farmer.dashboard'))
                elif role == 'buyer':
                    return redirect(url_for('buyer.dashboard'))
                elif role == 'supplier':
                    return redirect(url_for('supplier.dashboard'))
                else:
                    return redirect(url_for('landing'))
            else:
                flash('Registration failed. Please try again.', 'danger')
        
        # If errors, re-render form with errors
        return render_template('auth/register.html', 
                             errors=errors,
                             form_data=request.form)
    
    return render_template('auth/register.html', errors={}, form_data={})

@auth_bp.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile page"""
    errors = {}
    
    if request.method == 'POST':
        # Get form data
        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip()
        location = request.form.get('location', '')
        capital = request.form.get('capital', '0')
        
        # Password change fields
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_new_password = request.form.get('confirm_new_password', '')
        
        # Validation
        if not full_name:
            errors['full_name'] = 'Full name is required'
        
        if g.user['role'] == 'farmer' and not location:
            errors['location'] = 'Location is required for farmers'
        
        # Password change validation (only if current password is provided)
        if current_password:
            if not new_password:
                errors['new_password'] = 'New password is required'
            elif len(new_password) < 8:
                errors['new_password'] = 'Password must be at least 8 characters long'
            
            if not confirm_new_password:
                errors['confirm_new_password'] = 'Please confirm your new password'
            elif new_password != confirm_new_password:
                errors['confirm_new_password'] = 'Passwords do not match'
            
            # Verify current password
            if not check_password_hash(g.user['password_hash'], current_password):
                errors['current_password'] = 'Current password is incorrect'
        
        # If no errors, update profile
        if not errors:
            # Process capital for farmers
            if g.user['role'] == 'farmer':
                try:
                    capital = float(capital) if capital else 0
                except ValueError:
                    capital = 0
            else:
                capital = g.user['capital']  # Keep existing capital for non-farmers
            
            # Update user profile
            update_db('''
                UPDATE users 
                SET full_name = ?, phone = ?, location = ?, capital = ?
                WHERE id = ?
            ''', [full_name, phone, location, capital, g.user['id']])
            
            # Update password if provided
            if current_password and new_password and not errors.get('current_password'):
                new_password_hash = generate_password_hash(new_password)
                update_db(
                    'UPDATE users SET password_hash = ? WHERE id = ?',
                    [new_password_hash, g.user['id']]
                )
                flash('Profile and password updated successfully', 'success')
            else:
                flash('Profile updated successfully', 'success')
            
            return redirect(url_for('auth.profile'))
        
        # If errors, re-render form with errors
        return render_template('auth/profile.html', 
                             errors=errors,
                             form_data=request.form)
    
    # Get user statistics based on role
    stats = {}
    
    if g.user['role'] == 'farmer':
        stats['batches_count'] = query_db(
            'SELECT COUNT(*) as count FROM batches WHERE farmer_id = ?',
            [g.user['id']],
            one=True
        )['count']
        
        stats['active_batches'] = query_db(
            'SELECT COUNT(*) as count FROM batches WHERE farmer_id = ? AND status = "active"',
            [g.user['id']],
            one=True
        )['count']
        
        stats['total_orders'] = query_db(
            'SELECT COUNT(*) as count FROM orders WHERE farmer_id = ?',
            [g.user['id']],
            one=True
        )['count']
    
    elif g.user['role'] == 'buyer':
        stats['orders_count'] = query_db(
            'SELECT COUNT(*) as count FROM orders WHERE buyer_id = ?',
            [g.user['id']],
            one=True
        )['count']
        
        stats['pending_orders'] = query_db(
            'SELECT COUNT(*) as count FROM orders WHERE buyer_id = ? AND status = "pending"',
            [g.user['id']],
            one=True
        )['count']
    
    elif g.user['role'] == 'supplier':
        stats['products_count'] = query_db(
            'SELECT COUNT(*) as count FROM supplier_products WHERE supplier_id = ?',
            [g.user['id']],
            one=True
        )['count']
        
        stats['active_products'] = query_db(
            'SELECT COUNT(*) as count FROM supplier_products WHERE supplier_id = ? AND quantity_available > 0',
            [g.user['id']],
            one=True
        )['count']
    
    return render_template('auth/profile.html', stats=stats, errors={}, form_data={})

@auth_bp.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    """Edit user profile"""
    if not g.user:
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        location = request.form.get('location')
        capital = request.form.get('capital')
        
        # Validation
        if not full_name:
            flash('Full name is required', 'danger')
            return render_template('auth/edit_profile.html')
        
        if g.user['role'] == 'farmer':
            if not location:
                flash('Location is required for farmers', 'danger')
                return render_template('auth/edit_profile.html')
            
            try:
                capital = float(capital) if capital else 0
            except ValueError:
                capital = 0
        else:
            location = g.user['location']  # Keep existing location for non-farmers
            capital = g.user['capital']    # Keep existing capital for non-farmers
        
        # Update user
        update_db('''
            UPDATE users 
            SET full_name = ?, phone = ?, location = ?, capital = ?
            WHERE id = ?
        ''', [full_name, phone, location, capital, g.user['id']])
        
        flash('Profile updated successfully', 'success')
        return redirect(url_for('auth.profile'))
    
    return render_template('auth/edit_profile.html')

@auth_bp.route('/change-password', methods=['GET', 'POST'])
def change_password():
    """Change user password"""
    if not g.user:
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # Validation
        if not all([current_password, new_password, confirm_password]):
            flash('Please fill in all fields', 'danger')
            return render_template('auth/change_password.html')
        
        # Check current password
        if not check_password_hash(g.user['password_hash'], current_password):
            flash('Current password is incorrect', 'danger')
            return render_template('auth/change_password.html')
        
        if new_password != confirm_password:
            flash('New passwords do not match', 'danger')
            return render_template('auth/change_password.html')
        
        if len(new_password) < 6:
            flash('Password must be at least 6 characters long', 'danger')
            return render_template('auth/change_password.html')
        
        # Update password
        new_password_hash = generate_password_hash(new_password)
        update_db(
            'UPDATE users SET password_hash = ? WHERE id = ?',
            [new_password_hash, g.user['id']]
        )
        
        flash('Password changed successfully', 'success')
        return redirect(url_for('auth.profile'))
    
    return render_template('auth/change_password.html')




# Decorators
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not g.user or g.user['role'] != role:
                flash('Access denied', 'danger')
                return redirect(url_for('auth.login'))
            return f(*args, **kwargs)
        return decorated
    return decorator
