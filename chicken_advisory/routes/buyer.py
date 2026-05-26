from flask import Blueprint, render_template, redirect, url_for, flash, request, g
from database import query_db, insert_db, update_db

buyer_bp = Blueprint('buyer', __name__)

@buyer_bp.route('/dashboard')
def dashboard():
    """Buyer dashboard"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get buyer statistics
    stats = {
        'total_orders': query_db(
            'SELECT COUNT(*) as count FROM orders WHERE buyer_id = ?',
            [g.user['id']],
            one=True
        )['count'],
        'pending_orders': query_db(
            'SELECT COUNT(*) as count FROM orders WHERE buyer_id = ? AND status = "pending"',
            [g.user['id']],
            one=True
        )['count'],
        'accepted_orders': query_db(
            'SELECT COUNT(*) as count FROM orders WHERE buyer_id = ? AND status = "accepted"',
            [g.user['id']],
            one=True
        )['count'],
        'delivered_orders': query_db(
            'SELECT COUNT(*) as count FROM orders WHERE buyer_id = ? AND status = "delivered"',
            [g.user['id']],
            one=True
        )['count']
    }
    
    # Get recent orders
    recent_orders = query_db('''
        SELECT o.*, b.production_type, b.quantity as batch_quantity,
               u.full_name as farmer_name, u.location as farmer_location
        FROM orders o
        JOIN batches b ON o.batch_id = b.id
        JOIN users u ON o.farmer_id = u.id
        WHERE o.buyer_id = ?
        ORDER BY o.created_at DESC
        LIMIT 5
    ''', [g.user['id']])
    
    # Convert created_at strings to datetime objects for recent orders
    from datetime import datetime
    for order in recent_orders:
        if order['created_at']:
            try:
                # Try different datetime formats that SQLite might use
                if 'T' in order['created_at']:
                    order['created_at'] = datetime.fromisoformat(order['created_at'])
                else:
                    order['created_at'] = datetime.strptime(order['created_at'], '%Y-%m-%d %H:%M:%S')
            except (ValueError, TypeError):
                # If conversion fails, keep as string and handle in template
                pass
    
    # Get available batches for ordering
    available_batches = query_db('''
        SELECT b.*, u.full_name as farmer_name, u.location as farmer_location,
               u.phone as farmer_phone
        FROM batches b
        JOIN users u ON b.farmer_id = u.id
        WHERE b.status = 'active'
        ORDER BY b.created_at DESC
        LIMIT 10
    ''')
    
    return render_template('buyer/dashboard.html',
                         stats=stats,
                         recent_orders=recent_orders,
                         available_batches=available_batches)

@buyer_bp.route('/batches')
def batches():
    """Browse available batches"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get filters
    location_filter = request.args.get('location')
    production_type_filter = request.args.get('production_type')
    
    # Build query
    query = '''
        SELECT b.*, u.full_name as farmer_name, u.location as farmer_location,
               u.phone as farmer_phone
        FROM batches b
        JOIN users u ON b.farmer_id = u.id
        WHERE b.status = 'active'
    '''
    params = []
    
    if location_filter:
        query += ' AND u.location = ?'
        params.append(location_filter)
    
    if production_type_filter:
        query += ' AND b.production_type = ?'
        params.append(production_type_filter)
    
    query += ' ORDER BY b.created_at DESC'
    
    batches = query_db(query, params)
    
    # Get unique locations and production types for filters
    locations = query_db('SELECT DISTINCT location FROM users WHERE role = "farmer" ORDER BY location')
    production_types = query_db('SELECT DISTINCT production_type FROM batches ORDER BY production_type')
    
    return render_template('buyer/batches.html',
                         batches=batches,
                         locations=locations,
                         production_types=production_types,
                         selected_location=location_filter,
                         selected_type=production_type_filter)

@buyer_bp.route('/batches/<int:batch_id>')
def batch_detail(batch_id):
    """View batch details"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get batch
    batch = query_db('''
        SELECT b.*, u.full_name as farmer_name, u.location as farmer_location,
               u.phone as farmer_phone, u.email as farmer_email
        FROM batches b
        JOIN users u ON b.farmer_id = u.id
        WHERE b.id = ? AND b.status = 'active'
    ''', [batch_id], one=True)
    
    if not batch:
        flash('Batch not found or not available', 'danger')
        return redirect(url_for('buyer.batches'))
    
    # Get batch records
    feeding_records = query_db('''
        SELECT * FROM feeding_records
        WHERE batch_id = ?
        ORDER BY age_in_days DESC
        LIMIT 5
    ''', [batch_id])
    
    growth_records = query_db('''
        SELECT * FROM growth_records
        WHERE batch_id = ?
        ORDER BY age_in_days DESC
        LIMIT 5
    ''', [batch_id])
    
    # Check if buyer already has an order for this batch
    existing_order = query_db('''
        SELECT * FROM orders
        WHERE batch_id = ? AND buyer_id = ?
    ''', [batch_id, g.user['id']], one=True)
    
    # Get other orders for this batch
    other_orders = query_db('''
        SELECT o.*, u.full_name as buyer_name
        FROM orders o
        JOIN users u ON o.buyer_id = u.id
        WHERE o.batch_id = ?
        ORDER BY o.created_at DESC
    ''', [batch_id])
    
    return render_template('buyer/batch_detail.html',
                         batch=batch,
                         feeding_records=feeding_records,
                         growth_records=growth_records,
                         existing_order=existing_order,
                         other_orders=other_orders)

@buyer_bp.route('/orders/new', methods=['POST'])
def create_order():
    """Create new order for supplier products"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    product_id = request.form.get('product_id')
    quantity_str = request.form.get('quantity')
    price_per_unit_str = request.form.get('price_per_unit')
    notes = request.form.get('notes')
    
    # Validation
    if not all([product_id, quantity_str, price_per_unit_str]):
        flash('Please fill in all required fields', 'danger')
        return redirect(url_for('buyer.orders'))
    
    # Convert to numbers after validation
    quantity = int(quantity_str)
    price_per_unit = float(price_per_unit_str)
    
    # Get product details
    product = query_db('''
        SELECT sp.*, u.full_name as supplier_name, u.id as supplier_id
        FROM supplier_products sp
        JOIN users u ON sp.supplier_id = u.id
        WHERE sp.id = ? AND sp.quantity_available > 0
    ''', [product_id], one=True)
    
    if not product:
        flash('Product not found or not available', 'danger')
        return redirect(url_for('storefront'))
    
    # Check if quantity is available
    if quantity > product['quantity_available']:
        flash(f'Only {product["quantity_available"]} {product["unit"]} available', 'danger')
        return redirect(url_for('storefront'))
    
    # Calculate total price
    total_price = quantity * price_per_unit
    
    # Create order (using supplier_products table reference)
    order_id = insert_db('''
        INSERT INTO orders (
            batch_id, farmer_id, buyer_id, quantity, price_per_unit, 
            total_price, status, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', [product_id, product['supplier_id'], g.user['id'], quantity, 
          price_per_unit, total_price, 'pending', notes])
    
    # Update product quantity
    new_quantity = product['quantity_available'] - quantity
    update_db('''
        UPDATE supplier_products 
        SET quantity_available = ?
        WHERE id = ?
    ''', [new_quantity, product_id])
    
    # Create notification for supplier
    insert_db('''
        INSERT INTO notifications (user_id, message)
        VALUES (?, ?)
    ''', [product['supplier_id'], f'New order received: {quantity} {product["unit"]} of {product["product_name"]}'])
    
    flash('Order placed successfully!', 'success')
    return redirect(url_for('buyer.orders'))

@buyer_bp.route('/orders')
def orders():
    """View buyer's orders"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get all orders for this buyer
    orders = query_db('''
        SELECT o.*, b.production_type, b.quantity as batch_quantity,
               u.full_name as farmer_name, u.location as farmer_location,
               u.phone as farmer_phone
        FROM orders o
        JOIN batches b ON o.batch_id = b.id
        JOIN users u ON o.farmer_id = u.id
        WHERE o.buyer_id = ?
        ORDER BY o.created_at DESC
    ''', [g.user['id']])
    
    # Convert created_at strings to datetime objects
    from datetime import datetime
    for order in orders:
        if order['created_at']:
            try:
                # Try different datetime formats that SQLite might use
                if 'T' in order['created_at']:
                    order['created_at'] = datetime.fromisoformat(order['created_at'])
                else:
                    order['created_at'] = datetime.strptime(order['created_at'], '%Y-%m-%d %H:%M:%S')
            except (ValueError, TypeError):
                # If conversion fails, keep as string and handle in template
                pass
    
    return render_template('buyer/orders.html', orders=orders)

@buyer_bp.route('/orders/<int:order_id>')
def order_detail(order_id):
    """View order details"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get order
    order = query_db('''
        SELECT o.*, b.production_type, b.quantity as batch_quantity,
               b.status as batch_status, b.market_date,
               u.full_name as farmer_name, u.location as farmer_location,
               u.phone as farmer_phone, u.email as farmer_email
        FROM orders o
        JOIN batches b ON o.batch_id = b.id
        JOIN users u ON o.farmer_id = u.id
        WHERE o.id = ? AND o.buyer_id = ?
    ''', [order_id, g.user['id']], one=True)
    
    if not order:
        flash('Order not found', 'danger')
        return redirect(url_for('buyer.orders'))
    
    return render_template('buyer/order_detail.html', order=order)

@buyer_bp.route('/orders/<int:order_id>/cancel', methods=['POST'])
def cancel_order(order_id):
    """Cancel pending order"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get order
    order = query_db('''
        SELECT * FROM orders
        WHERE id = ? AND buyer_id = ? AND status = 'pending'
    ''', [order_id, g.user['id']], one=True)
    
    if not order:
        flash('Order not found or cannot be cancelled', 'danger')
        return redirect(url_for('buyer.orders'))
    
    # Update order status
    update_db('''
        UPDATE orders SET status = ? 
        WHERE id = ?
    ''', ['cancelled', order_id])
    
    # Create notification for farmer
    insert_db('''
        INSERT INTO notifications (user_id, message)
        VALUES (?, ?)
    ''', [order['farmer_id'], f'Order cancelled: {order["quantity"]} units'])
    
    flash('Order cancelled successfully', 'success')
    return redirect(url_for('buyer.orders'))

@buyer_bp.route('/marketplace')
def marketplace():
    """Browse marketplace with advanced filters"""
    if not g.user or g.user['role'] != 'buyer':
        flash('Access denied', 'danger')
        return redirect(url_for('auth.login'))
    
    # Get filters
    location_filter = request.args.get('location')
    production_type_filter = request.args.get('production_type')
    min_quantity = request.args.get('min_quantity', type=int)
    max_quantity = request.args.get('max_quantity', type=int)
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    
    # Build query
    query = '''
        SELECT b.*, u.full_name as farmer_name, u.location as farmer_location,
               u.phone as farmer_phone,
               CASE 
                   WHEN b.quantity > 0 THEN (b.capital_allocated / b.quantity)
                   ELSE 0
               END as estimated_cost_per_unit
        FROM batches b
        JOIN users u ON b.farmer_id = u.id
        WHERE b.status = 'active'
    '''
    params = []
    
    if location_filter:
        query += ' AND u.location = ?'
        params.append(location_filter)
    
    if production_type_filter:
        query += ' AND b.production_type = ?'
        params.append(production_type_filter)
    
    if min_quantity:
        query += ' AND b.quantity >= ?'
        params.append(min_quantity)
    
    if max_quantity:
        query += ' AND b.quantity <= ?'
        params.append(max_quantity)
    
    query += ' ORDER BY b.created_at DESC'
    
    batches = query_db(query, params)
    
    # Apply price filtering after query (since it's calculated)
    if min_price or max_price:
        filtered_batches = []
        for batch in batches:
            if min_price and batch['estimated_cost_per_unit'] < min_price:
                continue
            if max_price and batch['estimated_cost_per_unit'] > max_price:
                continue
            filtered_batches.append(batch)
        batches = filtered_batches
    
    # Get filter options
    locations = query_db('SELECT DISTINCT location FROM users WHERE role = "farmer" ORDER BY location')
    production_types = query_db('SELECT DISTINCT production_type FROM batches ORDER BY production_type')
    
    # Get price ranges
    price_ranges = query_db('''
        SELECT 
            MIN(CASE WHEN b.quantity > 0 THEN (b.capital_allocated / b.quantity) ELSE 0 END) as min_price,
            MAX(CASE WHEN b.quantity > 0 THEN (b.capital_allocated / b.quantity) ELSE 0 END) as max_price
        FROM batches b
        WHERE b.status = 'active' AND b.quantity > 0
    ''', one=True)
    
    return render_template('buyer/marketplace.html',
                         batches=batches,
                         locations=locations,
                         production_types=production_types,
                         price_ranges=price_ranges,
                         selected_location=location_filter,
                         selected_type=production_type_filter,
                         selected_min_quantity=min_quantity,
                         selected_max_quantity=max_quantity,
                         selected_min_price=min_price,
                         selected_max_price=max_price)

@buyer_bp.route('/notifications')
def notifications():
    """View notifications"""
    if not g.user or g.user['role'] != 'buyer':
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
    
    return render_template('buyer/notifications.html', notifications=notifications)
