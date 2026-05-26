from flask import Blueprint, render_template, redirect, url_for, flash, request, g, abort
from database import query_db, insert_db, update_db
from models.prediction_engine import engine
from models.enhanced_prediction_engine import EnhancedPredictionEngine
from routes.auth import login_required, role_required
import json
from datetime import datetime, timedelta

farmer_bp = Blueprint('farmer', __name__, url_prefix='/farmer')

@farmer_bp.route('/dashboard')
@login_required
@role_required('farmer')
def dashboard():
    """Farmer dashboard"""
    # Get farmer statistics
    stats = {
        'active_batches': query_db(
            'SELECT COUNT(*) as count FROM batches WHERE farmer_id = ? AND status = "active"',
            [g.user['id']],
            one=True
        )['count'],
        'ready_batches': query_db(
            'SELECT COUNT(*) as count FROM batches WHERE farmer_id = ? AND status = "ready"',
            [g.user['id']],
            one=True
        )['count'],
        'pending_orders': query_db(
            'SELECT COUNT(*) as count FROM orders WHERE farmer_id = ? AND status = "pending"',
            [g.user['id']],
            one=True
        )['count'],
        'total_revenue': query_db(
            'SELECT SUM(total_price) as total FROM orders WHERE farmer_id = ? AND status IN ("accepted","delivered")',
            [g.user['id']],
            one=True
        )['total'] or 0
    }
    
    # Get last 5 batches for this farmer
    recent_batches = query_db('''
        SELECT * FROM batches 
        WHERE farmer_id = ?
        ORDER BY created_at DESC
        LIMIT 5
    ''', [g.user['id']])
    
    # Get last 5 pending orders
    pending_orders = query_db('''
        SELECT o.*, b.production_type, u.full_name as buyer_name
        FROM orders o
        JOIN batches b ON o.batch_id = b.id
        JOIN users u ON o.buyer_id = u.id
        WHERE o.farmer_id = ? AND o.status = "pending"
        ORDER BY o.created_at DESC
        LIMIT 5
    ''', [g.user['id']])
    
    return render_template('farmer/dashboard.html', 
                         stats=stats, 
                         recent_batches=recent_batches,
                         pending_orders=pending_orders)

@farmer_bp.route('/predictions')
@login_required
@role_required('farmer')
def predictions():
    """Prediction request page"""
    return render_template('farmer/predictions.html')

@farmer_bp.route('/predictions/results', methods=['POST'])
@login_required
@role_required('farmer')
def prediction_results():
    """Handle prediction request and show results"""
    production_type = request.form.get('production_type')
    location = request.form.get('location', getattr(g.user, 'location', 'Harare'))
    season = request.form.get('season')
    capital = float(request.form.get('capital', 0))
    month = int(request.form.get('month', datetime.now().month))
    
    # Validation
    if not all([production_type, location, season, capital]):
        flash('Please fill in all required fields', 'danger')
        return redirect(url_for('farmer.predictions'))
    
    # Get enhanced prediction with real-time data
    enhanced_engine = EnhancedPredictionEngine()
    result = enhanced_engine.generate_comprehensive_prediction(
        production_type, location, season, capital, month
    )
    
    # Save prediction to database
    prediction_id = insert_db('''
        INSERT INTO predictions (
            farmer_id, production_type, location, season, month, capital_input,
            predicted_demand, risk_level, recommended_qty, 
            projected_profit, full_result_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', [
        g.user['id'], production_type, location, season, month, capital,
        result['predicted_demand'], result['risk_level'], result['recommended_quantity'],
        result['projected_profit'], json.dumps(result), datetime.now()
    ])
    
    return render_template('farmer/enhanced_prediction_results.html', 
                         result=result,
                         prediction_id=prediction_id)

@farmer_bp.route('/batches')
@login_required
@role_required('farmer')
def batches():
    """Manage batches"""
    # Get all batches for this farmer with order count
    batches = query_db('''
        SELECT b.*, 
               COUNT(o.id) as order_count,
               SUM(CASE WHEN o.status = 'delivered' THEN o.quantity ELSE 0 END) as sold_quantity
        FROM batches b
        LEFT JOIN orders o ON b.id = o.batch_id
        WHERE b.farmer_id = ?
        GROUP BY b.id
        ORDER BY b.created_at DESC
    ''', [g.user['id']])
    
    return render_template('farmer/batches.html', batches=batches)

@farmer_bp.route('/batches/create', methods=['GET', 'POST'])
@login_required
@role_required('farmer')
def create_batch():
    """Create new batch"""
    if request.method == 'POST':
        production_type = request.form.get('production_type')
        quantity = int(request.form.get('quantity'))
        market_date = request.form.get('market_date')
        capital_allocated = float(request.form.get('capital_allocated', 0))
        notes = request.form.get('notes')
        
        # Validation
        if not all([production_type, quantity, market_date, capital_allocated]):
            flash('Please fill in all required fields', 'danger')
            return render_template('farmer/create_batch.html')
        
        if quantity <= 0:
            flash('Quantity must be greater than 0', 'danger')
            return render_template('farmer/create_batch.html')
        
        # Insert new batch
        batch_id = insert_db('''
            INSERT INTO batches (
                farmer_id, production_type, quantity, capital_allocated,
                market_date, status, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', [g.user['id'], production_type, quantity, capital_allocated, 
              market_date, 'active', notes, datetime.now()])
        
        flash('Batch created successfully!', 'success')
        return redirect(url_for('farmer.batches'))
    
    return render_template('farmer/create_batch.html')

@farmer_bp.route('/batches/<int:batch_id>')
@login_required
@role_required('farmer')
def batch_detail(batch_id):
    """Batch detail page"""
    # Get batch and verify ownership
    batch = query_db('''
        SELECT * FROM batches
        WHERE id = ? AND farmer_id = ?
    ''', [batch_id, g.user['id']], one=True)
    
    if not batch:
        flash('Batch not found', 'danger')
        return redirect(url_for('farmer.batches'))
    
    # Get feeding records
    feeding_records = query_db('''
        SELECT * FROM feeding_records
        WHERE batch_id = ?
        ORDER BY age_in_days
    ''', [batch_id])
    
    # Get growth records
    growth_records = query_db('''
        SELECT * FROM growth_records
        WHERE batch_id = ?
        ORDER BY age_in_days
    ''', [batch_id])
    
    # Get orders
    orders = query_db('''
        SELECT o.*, u.full_name as buyer_name, u.phone as buyer_phone
        FROM orders o
        JOIN users u ON o.buyer_id = u.id
        WHERE o.batch_id = ?
        ORDER BY o.created_at DESC
    ''', [batch_id])
    
    # Calculate statistics
    total_feed_used = sum(record['feed_quantity_kg'] for record in feeding_records)
    current_estimated_weight = 0
    mortality_rate = 0
    
    if growth_records:
        latest_record = growth_records[-1]
        current_estimated_weight = latest_record['average_weight_kg']
        total_mortality = sum(record['mortality_count'] for record in growth_records)
        mortality_rate = (total_mortality / batch['quantity']) * 100 if batch['quantity'] > 0 else 0
    
    return render_template('farmer/batch_detail.html',
                         batch=batch,
                         feeding_records=feeding_records,
                         growth_records=growth_records,
                         orders=orders,
                         total_feed_used=total_feed_used,
                         current_estimated_weight=current_estimated_weight,
                         mortality_rate=mortality_rate)

@farmer_bp.route('/batches/<int:batch_id>/feeding', methods=['POST'])
@login_required
@role_required('farmer')
def add_feeding_record(batch_id):
    """Add feeding record"""
    # Verify batch ownership
    batch = query_db('''
        SELECT id FROM batches
        WHERE id = ? AND farmer_id = ?
    ''', [batch_id, g.user['id']], one=True)
    
    if not batch:
        flash('Batch not found', 'danger')
        return redirect(url_for('farmer.batches'))
    
    age_in_days = int(request.form.get('age_in_days'))
    feed_type = request.form.get('feed_type')
    feed_quantity = float(request.form.get('feed_quantity'))
    water_liters = float(request.form.get('water_liters'))
    
    # Insert feeding record
    insert_db('''
        INSERT INTO feeding_records (
            batch_id, age_in_days, feed_type, feed_quantity_kg, water_liters, created_at
        ) VALUES (?, ?, ?, ?, ?, ?)
    ''', [batch_id, age_in_days, feed_type, feed_quantity, water_liters, datetime.now()])
    
    flash('Feeding record added successfully', 'success')
    return redirect(url_for('farmer.batch_detail', batch_id=batch_id))

@farmer_bp.route('/batches/<int:batch_id>/growth', methods=['POST'])
@login_required
@role_required('farmer')
def add_growth_record(batch_id):
    """Add growth record"""
    # Verify batch ownership
    batch = query_db('''
        SELECT id FROM batches
        WHERE id = ? AND farmer_id = ?
    ''', [batch_id, g.user['id']], one=True)
    
    if not batch:
        flash('Batch not found', 'danger')
        return redirect(url_for('farmer.batches'))
    
    age_in_days = int(request.form.get('age_in_days'))
    average_weight = float(request.form.get('average_weight'))
    sample_size = int(request.form.get('sample_size'))
    mortality_count = int(request.form.get('mortality_count', 0))
    
    # Insert growth record
    insert_db('''
        INSERT INTO growth_records (
            batch_id, age_in_days, average_weight_kg, sample_size, mortality_count, created_at
        ) VALUES (?, ?, ?, ?, ?, ?)
    ''', [batch_id, age_in_days, average_weight, sample_size, mortality_count, datetime.now()])
    
    flash('Growth record added successfully', 'success')
    return redirect(url_for('farmer.batch_detail', batch_id=batch_id))

@farmer_bp.route('/batches/<int:batch_id>/status', methods=['POST'])
@login_required
@role_required('farmer')
def update_batch_status(batch_id):
    """Update batch status"""
    # Verify batch ownership
    batch = query_db('''
        SELECT id, status FROM batches
        WHERE id = ? AND farmer_id = ?
    ''', [batch_id, g.user['id']], one=True)
    
    if not batch:
        flash('Batch not found', 'danger')
        return redirect(url_for('farmer.batches'))
    
    new_status = request.form.get('status')
    if new_status not in ['active', 'ready', 'sold']:
        flash('Invalid status', 'danger')
        return redirect(url_for('farmer.batch_detail', batch_id=batch_id))
    
    # Update batch status
    update_db('''
        UPDATE batches SET status = ? WHERE id = ?
    ''', [new_status, batch_id])
    
    # If status is 'ready', create notification for all buyers
    if new_status == 'ready':
        buyers = query_db('SELECT id FROM users WHERE role = "buyer"')
        for buyer in buyers:
            insert_db('''
                INSERT INTO notifications (user_id, message, created_at)
                VALUES (?, ?, ?)
            ''', [buyer['id'], f'New batch available for market: {batch_id}', datetime.now()])
    
    flash(f'Batch status updated to {new_status}', 'success')
    return redirect(url_for('farmer.batch_detail', batch_id=batch_id))

@farmer_bp.route('/batches/<int:batch_id>/delete', methods=['POST'])
@login_required
@role_required('farmer')
def delete_batch(batch_id):
    """Delete batch"""
    # Verify batch ownership
    batch = query_db('''
        SELECT id FROM batches
        WHERE id = ? AND farmer_id = ?
    ''', [batch_id, g.user['id']], one=True)
    
    if not batch:
        flash('Batch not found', 'danger')
        return redirect(url_for('farmer.batches'))
    
    # Check if there are any accepted/delivered orders
    orders = query_db('''
        SELECT COUNT(*) as count FROM orders
        WHERE batch_id = ? AND status IN ('accepted', 'delivered')
    ''', [batch_id], one=True)
    
    if orders['count'] > 0:
        flash('Cannot delete batch with accepted or delivered orders', 'danger')
        return redirect(url_for('farmer.batch_detail', batch_id=batch_id))
    
    # Delete batch and all related records
    insert_db('DELETE FROM feeding_records WHERE batch_id = ?', [batch_id])
    insert_db('DELETE FROM growth_records WHERE batch_id = ?', [batch_id])
    insert_db('DELETE FROM orders WHERE batch_id = ?', [batch_id])
    insert_db('DELETE FROM batches WHERE id = ?', [batch_id])
    
    flash('Batch deleted successfully', 'success')
    return redirect(url_for('farmer.batches'))

@farmer_bp.route('/orders')
@login_required
@role_required('farmer')
def orders():
    """View orders"""
    # Get all orders for this farmer
    orders = query_db('''
        SELECT o.*, b.production_type, b.quantity as batch_quantity,
               u.full_name as buyer_name, u.phone as buyer_phone
        FROM orders o
        JOIN batches b ON o.batch_id = b.id
        JOIN users u ON o.buyer_id = u.id
        WHERE o.farmer_id = ?
        ORDER BY o.created_at DESC
    ''', [g.user['id']])
    
    return render_template('farmer/orders.html', orders=orders)

@farmer_bp.route('/orders/<int:order_id>/<action>', methods=['POST'])
@login_required
@role_required('farmer')
def order_action(order_id, action):
    """Handle order actions: accept, decline, deliver"""
    if action not in ['accept', 'decline', 'deliver']:
        flash('Invalid action', 'danger')
        return redirect(url_for('farmer.orders'))
    
    # Verify order ownership
    order = query_db('''
        SELECT o.*, b.production_type
        FROM orders o
        JOIN batches b ON o.batch_id = b.id
        WHERE o.id = ? AND o.farmer_id = ?
    ''', [order_id, g.user['id']], one=True)
    
    if not order:
        flash('Order not found', 'danger')
        return redirect(url_for('farmer.orders'))
    
    # Process different actions
    if action == 'accept':
        if order['status'] != 'pending':
            flash('Order can no longer be accepted', 'danger')
            return redirect(url_for('farmer.orders'))
        
        update_db('UPDATE orders SET status = "accepted" WHERE id = ?', [order_id])
        
        # Add total_price to farmer capital
        update_db('UPDATE users SET capital = capital + ? WHERE id = ?', 
                 [order['total_price'], g.user['id']])
        
        # Create notification for buyer
        insert_db('''
            INSERT INTO notifications (user_id, message, created_at)
            VALUES (?, ?, ?)
        ''', [order['buyer_id'], f'Order accepted: {order["quantity"]} {order["production_type"]} birds', datetime.now()])
        
        flash('Order accepted successfully', 'success')
    
    elif action == 'decline':
        if order['status'] != 'pending':
            flash('Order can no longer be declined', 'danger')
            return redirect(url_for('farmer.orders'))
        
        update_db('UPDATE orders SET status = "declined" WHERE id = ?', [order_id])
        
        # Create notification for buyer
        insert_db('''
            INSERT INTO notifications (user_id, message, created_at)
            VALUES (?, ?, ?)
        ''', [order['buyer_id'], f'Order declined: {order["quantity"]} {order["production_type"]} birds', datetime.now()])
        
        flash('Order declined', 'info')
    
    elif action == 'deliver':
        if order['status'] != 'accepted':
            flash('Order must be accepted before delivery', 'danger')
            return redirect(url_for('farmer.orders'))
        
        update_db('UPDATE orders SET status = "delivered" WHERE id = ?', [order_id])
        
        # Create notification for buyer
        insert_db('''
            INSERT INTO notifications (user_id, message, created_at)
            VALUES (?, ?, ?)
        ''', [order['buyer_id'], f'Order delivered: {order["quantity"]} {order["production_type"]} birds', datetime.now()])
        
        flash('Order marked as delivered', 'success')
    
    return redirect(url_for('farmer.orders'))

@farmer_bp.route('/notifications')
@login_required
@role_required('farmer')
def notifications():
    """View notifications"""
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
    
    return render_template('farmer/notifications.html', notifications=notifications)
