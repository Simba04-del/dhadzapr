import sqlite3
import os
import time
from datetime import datetime

DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'chicken_advisory.db')

def get_db():
    """Get database connection with row factory and timeout"""
    db = sqlite3.connect(DATABASE_PATH, timeout=60.0)
    db.row_factory = sqlite3.Row
    # Enable WAL mode for better concurrency
    db.execute('PRAGMA journal_mode=WAL')
    return db

def migrate_orders_table():
    """Migrate orders table to add 'cancelled' status to CHECK constraint"""
    db = get_db()
    
    # Check if migration is needed by checking the table schema
    cursor = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='orders'")
    result = cursor.fetchone()
    
    if result and "'cancelled'" not in result['sql']:
        # Migration needed: recreate orders table with updated constraint
        db.execute('''
            CREATE TABLE orders_new (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              batch_id INTEGER NOT NULL REFERENCES batches(id),
              farmer_id INTEGER NOT NULL REFERENCES users(id),
              buyer_id INTEGER NOT NULL REFERENCES users(id),
              quantity INTEGER NOT NULL,
              price_per_unit REAL NOT NULL,
              total_price REAL NOT NULL,
              status TEXT DEFAULT 'pending' 
                CHECK(status IN ('pending','accepted','declined','delivered','cancelled')),
              notes TEXT,
              created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Copy data from old table
        db.execute('''
            INSERT INTO orders_new (id, batch_id, farmer_id, buyer_id, quantity, price_per_unit, total_price, status, notes, created_at)
            SELECT id, batch_id, farmer_id, buyer_id, quantity, price_per_unit, total_price, status, notes, created_at
            FROM orders
        ''')
        
        # Drop old table and rename new one
        db.execute('DROP TABLE orders')
        db.execute('ALTER TABLE orders_new RENAME TO orders')
        
        db.commit()
        print("Orders table migrated successfully")
    
    db.close()

def init_db():
    """Initialize database with all tables"""
    db = get_db()
    
    # Run migration before creating tables
    migrate_orders_table()
    
    # Create users table
    db.execute('''
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          role TEXT NOT NULL CHECK(role IN ('farmer','buyer','supplier','admin')),
          full_name TEXT NOT NULL,
          email TEXT UNIQUE NOT NULL,
          password_hash TEXT NOT NULL,
          phone TEXT,
          location TEXT CHECK(location IS NULL OR location IN ('Harare','Seke','Murehwa','Mutare','Gweru','Masvingo')),
          capital REAL DEFAULT 0,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create batches table
    db.execute('''
        CREATE TABLE IF NOT EXISTS batches (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          farmer_id INTEGER NOT NULL REFERENCES users(id),
          production_type TEXT CHECK(production_type IN ('broiler','layer')),
          quantity INTEGER NOT NULL,
          capital_allocated REAL,
          market_date DATE,
          status TEXT DEFAULT 'active' 
            CHECK(status IN ('active','ready','sold')),
          notes TEXT,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create feeding_records table
    db.execute('''
        CREATE TABLE IF NOT EXISTS feeding_records (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          batch_id INTEGER NOT NULL REFERENCES batches(id),
          age_in_days INTEGER NOT NULL,
          feed_type TEXT CHECK(feed_type IN ('starter','grower','finisher')),
          feed_quantity_kg REAL,
          water_liters REAL,
          recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create growth_records table
    db.execute('''
        CREATE TABLE IF NOT EXISTS growth_records (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          batch_id INTEGER NOT NULL REFERENCES batches(id),
          age_in_days INTEGER NOT NULL,
          average_weight_kg REAL,
          sample_size INTEGER,
          mortality_count INTEGER DEFAULT 0,
          recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create orders table
    db.execute('''
        CREATE TABLE IF NOT EXISTS orders (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          batch_id INTEGER NOT NULL REFERENCES batches(id),
          farmer_id INTEGER NOT NULL REFERENCES users(id),
          buyer_id INTEGER NOT NULL REFERENCES users(id),
          quantity INTEGER NOT NULL,
          price_per_unit REAL NOT NULL,
          total_price REAL NOT NULL,
          status TEXT DEFAULT 'pending' 
            CHECK(status IN ('pending','accepted','declined','delivered','cancelled')),
          notes TEXT,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create supplier_products table
    db.execute('''
        CREATE TABLE IF NOT EXISTS supplier_products (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          supplier_id INTEGER NOT NULL REFERENCES users(id),
          product_name TEXT NOT NULL,
          category TEXT CHECK(category IN ('feed','chicks','medication',
            'equipment','other')),
          unit TEXT NOT NULL,
          price_per_unit REAL NOT NULL,
          quantity_available INTEGER,
          description TEXT,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create predictions table
    db.execute('''
        CREATE TABLE IF NOT EXISTS predictions (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          farmer_id INTEGER NOT NULL REFERENCES users(id),
          production_type TEXT,
          location TEXT,
          season TEXT,
          month INTEGER,
          capital_input REAL,
          predicted_demand INTEGER,
          risk_level TEXT,
          recommended_qty INTEGER,
          projected_profit REAL,
          full_result_json TEXT,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Add month column to existing predictions table if it doesn't exist
    try:
        db.execute('ALTER TABLE predictions ADD COLUMN month INTEGER')
    except sqlite3.OperationalError:
        # Column already exists
        pass
    
    # Create notifications table
    db.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL REFERENCES users(id),
          message TEXT NOT NULL,
          is_read INTEGER DEFAULT 0,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    db.commit()
    db.close()

def query_db(sql, args=(), one=False):
    """Execute query and return results with retry logic"""
    max_retries = 5
    for attempt in range(max_retries):
        try:
            db = get_db()
            cursor = db.execute(sql, args)
            result = cursor.fetchall()
            db.close()
            if one:
                return result[0] if result else None
            return result
        except sqlite3.OperationalError as e:
            if 'database is locked' in str(e) and attempt < max_retries - 1:
                time.sleep(0.1 * (attempt + 1))
                continue
            raise

def insert_db(sql, args=()):
    """Execute insert and return last row ID with retry logic"""
    max_retries = 5
    for attempt in range(max_retries):
        try:
            db = get_db()
            cursor = db.execute(sql, args)
            lastrowid = cursor.lastrowid
            db.commit()
            db.close()
            return lastrowid
        except sqlite3.OperationalError as e:
            if 'database is locked' in str(e) and attempt < max_retries - 1:
                time.sleep(0.1 * (attempt + 1))
                continue
            raise

def update_db(sql, args=()):
    """Execute update/delete and return affected rows with retry logic"""
    max_retries = 5
    for attempt in range(max_retries):
        try:
            db = get_db()
            cursor = db.execute(sql, args)
            affected = cursor.rowcount
            db.commit()
            db.close()
            return affected
        except sqlite3.OperationalError as e:
            if 'database is locked' in str(e) and attempt < max_retries - 1:
                time.sleep(0.1 * (attempt + 1))
                continue
            raise
