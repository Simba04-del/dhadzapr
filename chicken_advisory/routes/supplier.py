from flask import Blueprint, render_template, redirect, url_for, flash, request, g
from database import query_db, insert_db, update_db
from datetime import datetime

supplier_bp = Blueprint('supplier', __name__)

@supplier_bp.route('/dashboard')
def dashboard():
    """Supplier dashboard"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get supplier statistics
    stats = {
        'total_products': query_db(
            'SELECT COUNT(*) as count FROM supplier_products WHERE supplier_id = ?',
            [g.user['id']],
            one=True
        )['count'],
        'active_products': query_db(
            'SELECT COUNT(*) as count FROM supplier_products WHERE supplier_id = ? AND quantity_available > 0',
            [g.user['id']],
            one=True
        )['count'],
        'total_value': query_db(
            'SELECT SUM(price_per_unit * quantity_available) as total FROM supplier_products WHERE supplier_id = ? AND quantity_available > 0',
            [g.user['id']],
            one=True
        )['total'] or 0,
        'low_stock_items': query_db(
            'SELECT COUNT(*) as count FROM supplier_products WHERE supplier_id = ? AND quantity_available <= 10 AND quantity_available > 0',
            [g.user['id']],
            one=True
        )['count']
    }
    
    # Get recent products
    recent_products = query_db('''
        SELECT * FROM supplier_products
        WHERE supplier_id = ?
        ORDER BY created_at DESC
        LIMIT 5
    ''', [g.user['id']])
    
    # Get low stock products
    low_stock_products = query_db('''
        SELECT * FROM supplier_products
        WHERE supplier_id = ? AND quantity_available <= 10 AND quantity_available > 0
        ORDER BY quantity_available ASC
        LIMIT 5
    ''', [g.user['id']])
    
    return render_template('supplier/dashboard.html',
                         stats=stats,
                         recent_products=recent_products,
                         low_stock_products=low_stock_products)

@supplier_bp.route('/products')
def products():
    """Manage products"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get filter
    category_filter = request.args.get('category')
    
    # Build query
    query = 'SELECT * FROM supplier_products WHERE supplier_id = ?'
    params = [g.user['id']]
    
    if category_filter:
        query += ' AND category = ?'
        params.append(category_filter)
    
    query += ' ORDER BY created_at DESC'
    
    products = query_db(query, params)
    
    # Get categories for filter
    categories = query_db('''
        SELECT DISTINCT category FROM supplier_products 
        WHERE supplier_id = ? ORDER BY category
    ''', [g.user['id']])
    
    return render_template('supplier/products.html',
                         products=products,
                         categories=categories,
                         selected_category=category_filter)

@supplier_bp.route('/products/new', methods=['GET', 'POST'])
def new_product():
    """Add new product"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        product_name = request.form.get('product_name')
        category = request.form.get('category')
        unit = request.form.get('unit')
        price_per_unit = float(request.form.get('price_per_unit'))
        quantity_available = int(request.form.get('quantity_available'))
        description = request.form.get('description')
        
        # Validation
        valid_categories = ['feed', 'chicks', 'medication', 'equipment', 'other']
        if not all([product_name, category, unit, price_per_unit, quantity_available]):
            flash('Please fill in all required fields', 'danger')
            return render_template('supplier/new_product.html')
        
        if category not in valid_categories:
            flash('Invalid category selected', 'danger')
            return render_template('supplier/new_product.html')
        
        # Insert product
        product_id = insert_db('''
            INSERT INTO supplier_products (
                supplier_id, product_name, category, unit, price_per_unit,
                quantity_available, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', [g.user['id'], product_name, category, unit, price_per_unit,
              quantity_available, description])
        
        flash('Product added successfully!', 'success')
        return redirect(url_for('supplier.product_detail', product_id=product_id))
    
    return render_template('supplier/new_product.html')

@supplier_bp.route('/products/<int:product_id>')
def product_detail(product_id):
    """Product detail page"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get product
    product = query_db('''
        SELECT * FROM supplier_products
        WHERE id = ? AND supplier_id = ?
    ''', [product_id, g.user['id']], one=True)
    
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('supplier.products'))
    
    # Get sales history (simplified - would need orders table for real implementation)
    # For now, show product statistics
    stats = {
        'total_value': product['price_per_unit'] * product['quantity_available'],
        'days_since_added': (datetime.now().replace(tzinfo=None) - 
                           datetime.strptime(product['created_at'], '%Y-%m-%d %H:%M:%S')).days
    }
    
    return render_template('supplier/product_detail.html',
                         product=product,
                         stats=stats)

@supplier_bp.route('/products/<int:product_id>/edit', methods=['GET', 'POST'])
def edit_product(product_id):
    """Edit product"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get product
    product = query_db('''
        SELECT * FROM supplier_products
        WHERE id = ? AND supplier_id = ?
    ''', [product_id, g.user['id']], one=True)
    
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('supplier.products'))
    
    if request.method == 'POST':
        product_name = request.form.get('product_name')
        category = request.form.get('category')
        unit = request.form.get('unit')
        price_per_unit = float(request.form.get('price_per_unit'))
        quantity_available = int(request.form.get('quantity_available'))
        description = request.form.get('description')
        
        # Validation
        if not all([product_name, category, unit, price_per_unit, quantity_available]):
            flash('Please fill in all required fields', 'danger')
            return render_template('supplier/edit_product.html', product=product)
        
        # Update product
        update_db('''
            UPDATE supplier_products 
            SET product_name = ?, category = ?, unit = ?, price_per_unit = ?,
                quantity_available = ?, description = ?
            WHERE id = ?
        ''', [product_name, category, unit, price_per_unit, quantity_available,
              description, product_id])
        
        flash('Product updated successfully!', 'success')
        return redirect(url_for('supplier.product_detail', product_id=product_id))
    
    return render_template('supplier/edit_product.html', product=product)

@supplier_bp.route('/products/<int:product_id>/delete', methods=['POST'])
def delete_product(product_id):
    """Delete product"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get product
    product = query_db('''
        SELECT * FROM supplier_products
        WHERE id = ? AND supplier_id = ?
    ''', [product_id, g.user['id']], one=True)
    
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('supplier.products'))
    
    # Delete product
    update_db('DELETE FROM supplier_products WHERE id = ?', [product_id])
    
    flash('Product deleted successfully', 'success')
    return redirect(url_for('supplier.products'))

@supplier_bp.route('/products/<int:product_id>/stock', methods=['POST'])
def update_stock(product_id):
    """Update product stock"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get product
    product = query_db('''
        SELECT * FROM supplier_products
        WHERE id = ? AND supplier_id = ?
    ''', [product_id, g.user['id']], one=True)
    
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('supplier.products'))
    
    action = request.form.get('action')
    quantity = int(request.form.get('quantity'))
    
    if action == 'add':
        new_quantity = product['quantity_available'] + quantity
        message = f'Added {quantity} units to stock'
    elif action == 'remove':
        new_quantity = max(0, product['quantity_available'] - quantity)
        message = f'Removed {quantity} units from stock'
    else:
        flash('Invalid action', 'danger')
        return redirect(url_for('supplier.product_detail', product_id=product_id))
    
    # Update stock
    update_db('''
        UPDATE supplier_products SET quantity_available = ?
        WHERE id = ?
    ''', [new_quantity, product_id])
    
    flash(message, 'success')
    return redirect(url_for('supplier.product_detail', product_id=product_id))

@supplier_bp.route('/analytics')
def analytics():
    """Supplier analytics"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get product analytics
    products_by_category = query_db('''
        SELECT category, COUNT(*) as count, SUM(quantity_available) as total_quantity,
               SUM(price_per_unit * quantity_available) as total_value
        FROM supplier_products
        WHERE supplier_id = ? AND quantity_available > 0
        GROUP BY category
        ORDER BY total_value DESC
    ''', [g.user['id']])
    
    # Get top products by value
    top_products = query_db('''
        SELECT product_name, category, price_per_unit, quantity_available,
               (price_per_unit * quantity_available) as total_value
        FROM supplier_products
        WHERE supplier_id = ? AND quantity_available > 0
        ORDER BY total_value DESC
        LIMIT 10
    ''', [g.user['id']])
    
    # Get low stock items
    low_stock = query_db('''
        SELECT product_name, category, quantity_available, unit
        FROM supplier_products
        WHERE supplier_id = ? AND quantity_available <= 10 AND quantity_available > 0
        ORDER BY quantity_available ASC
    ''', [g.user['id']])
    
    # Get out of stock items
    out_of_stock = query_db('''
        SELECT product_name, category
        FROM supplier_products
        WHERE supplier_id = ? AND quantity_available = 0
        ORDER BY product_name
    ''', [g.user['id']])
    
    return render_template('supplier/analytics.html',
                         products_by_category=products_by_category,
                         top_products=top_products,
                         low_stock=low_stock,
                         out_of_stock=out_of_stock)

@supplier_bp.route('/customers')
def customers():
    """View customer information (simplified)"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get farmer and buyer statistics
    farmers = query_db('SELECT COUNT(*) as count FROM users WHERE role = "farmer"', one=True)['count']
    buyers = query_db('SELECT COUNT(*) as count FROM users WHERE role = "buyer"', one=True)['count']
    
    # Get farmers by location
    farmers_by_location = query_db('''
        SELECT location, COUNT(*) as count
        FROM users
        WHERE role = "farmer" AND location IS NOT NULL
        GROUP BY location
        ORDER BY count DESC
    ''')
    
    # Get buyers by location
    buyers_by_location = query_db('''
        SELECT location, COUNT(*) as count
        FROM users
        WHERE role = "buyer" AND location IS NOT NULL
        GROUP BY location
        ORDER BY count DESC
    ''')
    
    return render_template('supplier/customers.html',
                         total_farmers=farmers,
                         total_buyers=buyers,
                         farmers_by_location=farmers_by_location,
                         buyers_by_location=buyers_by_location)

@supplier_bp.route('/notifications')
def notifications():
    """View notifications"""
    if not g.user or g.user['role'] != 'supplier':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get notifications
    notifications = query_db('''
        SELECT * FROM notifications
        WHERE user_id = ?
        ORDER BY created_at DESC
    ''', [g.user['id']])
    
    # Mark all as read
    update_db('''
        UPDATE notifications SET is_read = 1
        WHERE user_id = ?
    ''', [g.user['id']])
    
    return render_template('supplier/notifications.html', notifications=notifications)
