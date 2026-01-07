import traceback
from flask import Flask, request, jsonify, send_from_directory, abort
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Order, OrderItem, Product
from datetime import datetime, timezone, timedelta
from sqlalchemy import text
import json
import os   
import random
import string
from urllib.parse import unquote
import time

app = Flask(__name__)
CORS(app)

app.config['SECRET_KEY'] = 'demess-secret-key-2025'
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost/demess_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 299
}

db.init_app(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.normpath(os.path.join(BASE_DIR, '..', 'frontend'))
ROOT_DIR = os.path.normpath(os.path.join(BASE_DIR, '..'))

RESOURCE_FOLDERS = [
    'header foto',
    'logo payment',
    'produk home',
    'produk shop'
]

with app.app_context():
    try:
        db.create_all()
        print("✅ Database tables created successfully")
        
        admin_user = User.query.filter_by(email='admin@demess.com').first()
        if not admin_user:
            admin = User(
                name='Admin Demess',
                email='admin@demess.com',
                password=generate_password_hash('admin123', method='pbkdf2:sha256'),
                is_admin=True,
                created_at=datetime.utcnow()
            )
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin user created: admin@demess.com / admin123")
        else:
            try:
                if not check_password_hash(admin_user.password, 'admin123'):
                    print("⚠️ Admin password hash invalid, updating...")
                    admin_user.password = generate_password_hash('admin123', method='pbkdf2:sha256')
                    db.session.commit()
                    print("✅ Admin password updated with new hash")
            except Exception as hash_error:
                print(f"⚠️ Hash error: {hash_error}, updating admin password...")
                admin_user.password = generate_password_hash('admin123', method='pbkdf2:sha256')
                db.session.commit()
                print("✅ Admin password recreated")
            
    except Exception as e:
        print(f"❌ Database initialization error: {e}")
        print(f"❌ Traceback: {traceback.format_exc()}")

@app.route("/", methods=["GET"])
def index():
    return send_from_directory(FRONTEND_DIR, "index.htm")

@app.route("/<path:filename>")
def frontend_files(filename):
    if filename.startswith("api/"):
        abort(404)

    filename = unquote(filename)

    candidate = os.path.normpath(os.path.join(FRONTEND_DIR, filename))
    if os.path.isfile(candidate):
        return send_from_directory(FRONTEND_DIR, filename)

    candidate_root = os.path.normpath(os.path.join(ROOT_DIR, filename))
    if os.path.isfile(candidate_root):
        return send_from_directory(ROOT_DIR, filename)

    for folder in RESOURCE_FOLDERS:
        candidate_res = os.path.join(ROOT_DIR, folder, os.path.basename(filename))
        if os.path.isfile(candidate_res):
            return send_from_directory(os.path.join(ROOT_DIR, folder), os.path.basename(filename))
    abort(404)

@app.route("/api/register", methods=["POST"])
def register():
    try:
        data = request.get_json()

        if not data or not data.get("email") or not data.get("password"):
            return jsonify({"success": False, "message": "Email & password required"}), 400

        if User.query.filter_by(email=data["email"]).first():
            return jsonify({"success": False, "message": "Email already registered"}), 400

        user = User(
            name=data.get("name", ""),
            email=data["email"],
            password=generate_password_hash(data["password"], method='pbkdf2:sha256'),
            phone=data.get("phone", ""),
            address=data.get("address", ""),
            created_at=datetime.utcnow()
        )

        db.session.add(user)
        db.session.commit()

        return jsonify({
            "success": True, 
            "message": "User registered successfully",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email
            }
        }), 201

    except Exception as e:
        print("❌ Registration error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/api/login", methods=["POST"])
def login():
    try:
        data = request.get_json()

        if not data or not data.get("email") or not data.get("password"):
            return jsonify({"success": False, "message": "Email and password required"}), 400

        user = User.query.filter_by(email=data.get("email")).first()
        if not user:
            return jsonify({"success": False, "message": "Invalid email or password"}), 401
        
        print(f"🔐 Login attempt for: {data.get('email')}")
        print(f"📝 Stored hash length: {len(user.password) if user.password else 0}")
        
        try:
            password_valid = check_password_hash(user.password, data.get("password"))
        except Exception as hash_error:
            print(f"⚠️ Hash check error: {hash_error}")
            if user.password == data.get("password"):
                user.password = generate_password_hash(data.get("password"), method='pbkdf2:sha256')
                db.session.commit()
                password_valid = True
                print("⚠️ Plaintext password detected and updated to hash")
            else:
                password_valid = False
        
        if not password_valid:
            return jsonify({"success": False, "message": "Invalid email or password"}), 401

        return jsonify({
            "success": True,
            "message": "Login successful",
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "is_admin": user.is_admin or False
            }
        })

    except Exception as e:
        print("❌ Login error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": "Authentication error"}), 500

@app.route("/api/admin/products/sync", methods=["POST"])
def sync_products_to_db():
    try:
        data = request.get_json()
        products = data.get("products", [])
        action = data.get("action", "sync_all_products")
        
        if not products:
            return jsonify({"success": False, "message": "No products to sync"}), 400
        
        print(f"🔄 Syncing {len(products)} products to database...")
        
        synced_count = 0
        updated_count = 0
        
        for product_data in products:
            try:
                product_id = product_data.get("id")
                if not product_id:
                    print(f"⚠️ Skipping product without ID: {product_data.get('name')}")
                    continue
                
                existing_product = Product.query.filter_by(id=product_id).first()
                
                if existing_product:
                    existing_product.name = product_data.get("name", existing_product.name)
                    existing_product.price = product_data.get("price", existing_product.price)
                    existing_product.original_price = product_data.get("original_price", existing_product.original_price)
                    existing_product.category = product_data.get("category", existing_product.category)
                    existing_product.image_url = product_data.get("image_url", existing_product.image_url)
                    existing_product.stock = product_data.get("stock", existing_product.stock)
                    existing_product.is_discount = product_data.get("is_discount", existing_product.is_discount)
                    existing_product.sizes = json.dumps(product_data.get("sizes", []))
                    existing_product.updated_at = datetime.utcnow()
                    updated_count += 1
                    print(f"  🔄 Updated product: {existing_product.name} (ID: {product_id})")
                else:
                    new_product = Product(
                        id=product_id,
                        name=product_data.get("name"),
                        price=product_data.get("price", 0),
                        original_price=product_data.get("original_price", product_data.get("price", 0)),
                        category=product_data.get("category", "tees"),
                        image_url=product_data.get("image_url", ""),
                        stock=product_data.get("stock", 0),
                        is_discount=product_data.get("is_discount", False),
                        sizes=json.dumps(product_data.get("sizes", [
                            {"size": "S", "available": True},
                            {"size": "M", "available": True},
                            {"size": "L", "available": True},
                            {"size": "XL", "available": True}
                        ])),
                        created_at=datetime.utcnow()
                    )
                    db.session.add(new_product)
                    synced_count += 1
                    print(f"  ✅ Added new product: {new_product.name} (ID: {product_id})")
                    
            except Exception as e:
                print(f"❌ Error processing product {product_data.get('name')}: {e}")
                continue
        
        db.session.commit()
        print(f"✅ Database commit successful. Added: {synced_count}, Updated: {updated_count}")
        
        return jsonify({
            "success": True,
            "message": f"Synced {synced_count} new products, updated {updated_count} products",
            "synced_count": synced_count,
            "updated_count": updated_count,
            "total": synced_count + updated_count
        })
        
    except Exception as e:
        db.session.rollback()
        print("❌ Sync products error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": f"Sync failed: {str(e)}"}), 500

@app.route("/api/admin/products", methods=["GET"])
def get_products_from_db():
    try:
        products = Product.query.order_by(Product.id.desc()).all()
        
        products_data = []
        for product in products:
            try:
                products_data.append({
                    "id": product.id,
                    "name": product.name,
                    "price": product.price,
                    "original_price": product.original_price,
                    "category": product.category,
                    "image_url": product.image_url,
                    "stock": product.stock,
                    "is_discount": product.is_discount,
                    "sizes": json.loads(product.sizes) if product.sizes else [],
                    "created_at": product.created_at.isoformat() if product.created_at else None,
                    "updated_at": product.updated_at.isoformat() if product.updated_at else None
                })
            except Exception as e:
                print(f"⚠️ Error processing product {product.id}: {e}")
                continue
        
        return jsonify({
            "success": True,
            "products": products_data,
            "count": len(products_data)
        })
        
    except Exception as e:
        print("❌ Get products error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/api/admin/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    try:
        print(f"🗑️ Deleting product ID: {product_id}")
        
        product = Product.query.get(product_id)
        
        if not product:
            return jsonify({"success": False, "message": f"Product {product_id} not found"}), 404
        
        db.session.delete(product)
        db.session.commit()
        
        print(f"✅ Product {product_id} deleted successfully")
        
        return jsonify({
            "success": True,
            "message": f"Product '{product.name}' deleted successfully",
            "deleted_id": product_id
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Delete product error: {e}")
        print(f"❌ Traceback: {traceback.format_exc()}")
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/api/users", methods=["GET"])
def get_users():
    try:
        users = User.query.all()
        return jsonify({
            "success": True,
            "data": [
                {
                    "id": u.id,
                    "name": u.name,
                    "email": u.email,
                    "phone": u.phone,
                    "address": u.address,
                    "is_admin": u.is_admin or False,
                    "created_at": u.created_at.isoformat() if u.created_at else None
                } for u in users
            ],
            "count": len(users)
        })
    except Exception as e:
        print("❌ Get users error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/api/admin/orders", methods=["GET"])
def get_all_orders():
    try:
        recent_only = request.args.get('recent', 'false').lower() == 'true'
        
        if recent_only:
            seven_days_ago = datetime.utcnow() - timedelta(days=7)
            orders = Order.query.filter(Order.created_at >= seven_days_ago)\
                                .order_by(Order.created_at.desc()).all()
        else:
            orders = Order.query.order_by(Order.created_at.desc()).all()
        
        print(f"📦 Fetching {len(orders)} orders from database")
        
        orders_data = []
        for order in orders:
            try:
                user = User.query.get(order.user_id)
                order_items = OrderItem.query.filter_by(order_id=order.id).all()
                
                shipping_address = {}
                if order.shipping_address:
                    try:
                        shipping_address = json.loads(order.shipping_address)
                    except:
                        shipping_address = {"address": str(order.shipping_address)}
                
                proof_data = None
                if order.proof_data:
                    try:
                        proof_data = json.loads(order.proof_data)
                    except:
                        proof_data = {"data": order.proof_data}
                
                orders_data.append({
                    "id": order.id,
                    "order_number": order.order_number,
                    "user_id": order.user_id,
                    "user_email": user.email if user else "Unknown",
                    "user_name": user.name if user else "Unknown",
                    "order_date": order.created_at.isoformat() if order.created_at else None,
                    "total": float(order.total) if order.total else 0,
                    "subtotal": float(order.subtotal) if order.subtotal else 0,
                    "discount_amount": float(order.discount_amount) if order.discount_amount else 0,
                    "shipping_cost": float(order.shipping_cost) if order.shipping_cost else 0,
                    "payment_method": order.payment_method or "Unknown",
                    "shipping_method": order.shipping_method or "Unknown",
                    "status": order.status or "Pending",
                    "delivery_message": order.delivery_message or "",
                    "shipping_address": shipping_address,
                    "proof_data": proof_data,
                    "payment_proof": bool(order.proof_data),
                    "items": [
                        {
                            "id": item.id,
                            "product_id": item.product_id,
                            "product_name": item.product_name or "Unknown Product",
                            "price": float(item.price) if item.price else 0,
                            "quantity": item.quantity or 1,
                            "size": item.size or "M",
                            "image": item.image or ""
                        } for item in order_items
                    ],
                    "item_count": len(order_items),
                    "created_at": order.created_at.isoformat() if order.created_at else None,
                    "updated_at": order.updated_at.isoformat() if order.updated_at else None
                })
            except Exception as e:
                print(f"⚠️ Error processing order {order.id}: {e}")
                continue
        
        total_revenue = sum(order.get('total', 0) for order in orders_data)
        
        return jsonify({
            "success": True,
            "orders": orders_data,
            "count": len(orders_data),
            "total_revenue": total_revenue
        })
        
    except Exception as e:
        print("❌ Get all orders error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/api/users/<int:user_id>", methods=["PUT"])
def update_user(user_id):
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404

        data = request.get_json()
        if data.get("name"):
            user.name = data["name"]
        if data.get("phone"):
            user.phone = data["phone"]
        if data.get("address"):
            user.address = data["address"]

        db.session.commit()
        return jsonify({
            "success": True, 
            "message": "User updated successfully",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "phone": user.phone,
                "address": user.address
            }
        })

    except Exception as e:
        db.session.rollback()
        print("❌ Update user error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/api/users/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    try:
        db.session.execute(text("""
            DELETE FROM order_items 
            WHERE order_id IN (
                SELECT id FROM orders WHERE user_id = :uid
            )
        """), {"uid": user_id})

        db.session.execute(
            text("DELETE FROM orders WHERE user_id = :uid"),
            {"uid": user_id}
        )

        db.session.execute(
            text("DELETE FROM users WHERE id = :uid"),
            {"uid": user_id}
        )

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "User & related orders deleted successfully"
        })

    except Exception as e:
        db.session.rollback()
        print("❌ Delete user error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500
    
@app.route('/api/checkout', methods=['POST'])
def checkout():
    try:
        print("📦 Checkout endpoint called")
        data = request.get_json()
        print("📊 Received checkout data keys:", data.keys() if data else "No data")
        
        if not data or 'user_email' not in data:
            return jsonify({'success': False, 'message': 'User email required'}), 400
        
        user = User.query.filter_by(email=data['user_email']).first()
        
        if not user:
            print(f"❌ User not found: {data['user_email']}")
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        user_id = user.id
        order_number = 'DEM-' + str(int(time.time() * 1000))[-8:]
        
        print(f"✅ User found: {user.email}, ID: {user_id}")
        print(f"📄 Creating order: {order_number}")
        
        shipping_address = data.get('shipping_address', {})
        if isinstance(shipping_address, dict):
            address_json = json.dumps(shipping_address)
        else:
            address_json = json.dumps({"address": str(shipping_address)})
        
        subtotal = float(data.get('subtotal', 0))
        discount_amount = float(data.get('discount_amount', 0))
        shipping_cost = float(data.get('shipping_cost', 15000))
        total = float(data.get('total', subtotal - discount_amount + shipping_cost))
        
        print(f"💰 Amounts - Subtotal: {subtotal}, Discount: {discount_amount}, Shipping: {shipping_cost}, Total: {total}")
        
        new_order = Order(
            user_id=user_id,
            order_number=order_number,
            total=total,
            subtotal=subtotal,
            discount_amount=discount_amount,
            shipping_cost=shipping_cost,
            payment_method=data.get('payment_method', 'Unknown'),
            shipping_method=data.get('shipping_method', 'Unknown'),
            shipping_address=address_json,
            delivery_message=data.get('delivery_message', ''),
            status='Pending Payment',
            created_at=datetime.utcnow()
        )
        
        db.session.add(new_order)
        db.session.flush()  
        
        order_id = new_order.id
        print(f"✅ Order created with ID: {order_id}")
        
        products = data.get('products', [])
        print(f"🛍️ Processing {len(products)} products")
        
        for product in products:
            try:
                order_item = OrderItem(
                    order_id=order_id,
                    product_id=product.get('id', 0),
                    product_name=product.get('name', 'Unknown Product'),
                    price=float(product.get('price', 0)),
                    quantity=int(product.get('quantity', 1)),
                    size=product.get('size', 'M'),
                    image=product.get('image', '')
                )
                db.session.add(order_item)
                print(f"  ✅ Added item: {product.get('name')} x{product.get('quantity', 1)}")
            except Exception as e:
                print(f"  ❌ Error adding product {product.get('name')}: {e}")
                continue
        
        db.session.commit()
        print("✅ Database transaction committed")
        
        return jsonify({
            'success': True,
            'message': 'Order created successfully',
            'order_number': order_number,
            'order_id': order_id,
            'user_email': user.email
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Checkout error: {str(e)}")
        print(f"❌ Traceback: {traceback.format_exc()}")
        return jsonify({'success': False, 'message': f'Checkout failed: {str(e)}'}), 500

@app.route("/api/user/orders", methods=["GET"])
def get_user_orders():
    try:
        user_email = request.args.get("email")
        
        if not user_email:
            return jsonify({"success": False, "message": "Email required"}), 400
        
        print(f"📧 Fetching orders for user: {user_email}")
        
        user = User.query.filter_by(email=user_email).first()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404
        
        orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
        
        orders_data = []
        for order in orders:
            order_items = OrderItem.query.filter_by(order_id=order.id).all()
            
            proof_data = None
            if order.proof_data:
                try:
                    proof_data = json.loads(order.proof_data)
                except:
                    proof_data = order.proof_data
            
            shipping_address = {}
            if order.shipping_address:
                try:
                    shipping_address = json.loads(order.shipping_address)
                except:
                    shipping_address = {"address": str(order.shipping_address)}
            
            orders_data.append({
                "id": order.id,
                "order_number": order.order_number,
                "order_date": order.created_at.isoformat() if order.created_at else None,
                "total": float(order.total) if order.total else 0,
                "subtotal": float(order.subtotal) if order.subtotal else 0,
                "discount_amount": float(order.discount_amount) if order.discount_amount else 0,
                "shipping_cost": float(order.shipping_cost) if order.shipping_cost else 0,
                "status": order.status or "Pending",
                "payment_method": order.payment_method or "Unknown",
                "shipping_method": order.shipping_method or "Unknown",
                "delivery_message": order.delivery_message or "",
                "shipping_address": shipping_address,
                "payment_proof": bool(order.proof_data),
                "proof_data": proof_data,
                "items": [
                    {
                        "product_id": item.product_id,
                        "product_name": item.product_name,
                        "price": float(item.price) if item.price else 0,
                        "quantity": item.quantity or 1,
                        "size": item.size or "M",
                        "image": item.image or ""
                    } for item in order_items
                ],
                "item_count": len(order_items)
            })
        
        print(f"✅ Found {len(orders_data)} orders for user {user_email}")
        
        return jsonify({
            "success": True,
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email
            },
            "orders": orders_data,
            "count": len(orders_data)
        })
        
    except Exception as e:
        print("❌ Error fetching user orders:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/api/payment-proof/upload', methods=['POST'])
def upload_payment_proof():
    try:
        data = request.get_json()
        order_number = data.get('order_number')
        user_email = data.get('user_email')
        proof_data = data.get('proof_data', {})
        
        print(f"📤 Uploading payment proof for order: {order_number}, user: {user_email}")
        
        if not order_number or not user_email:
            return jsonify({'success': False, 'message': 'Missing required fields'}), 400
        
        user = User.query.filter_by(email=user_email).first()
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        order = Order.query.filter_by(
            order_number=order_number,
            user_id=user.id
        ).first()
        
        if not order:
            return jsonify({'success': False, 'message': 'Order not found'}), 404
        
        order.proof_data = json.dumps(proof_data)
        order.status = 'Verifying Payment'
        order.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        print(f"✅ Payment proof uploaded for order {order_number}")
        
        return jsonify({
            'success': True,
            'message': 'Payment proof uploaded successfully',
            'order_number': order_number,
            'status': 'Verifying Payment'
        })
        
    except Exception as e:
        db.session.rollback()
        print("❌ Upload payment proof error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/user/orders-with-proof', methods=['GET'])
def get_orders_with_proof():
    try:
        user_email = request.args.get('email')
        
        if not user_email:
            return jsonify({'success': False, 'message': 'Email required'}), 400
        
        user = User.query.filter_by(email=user_email).first()
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
        
        orders_data = []
        for order in orders:
            order_items = OrderItem.query.filter_by(order_id=order.id).all()
            
            proof_data = None
            if order.proof_data:
                try:
                    proof_data = json.loads(order.proof_data)
                except:
                    proof_data = order.proof_data
            
            orders_data.append({
                "id": order.id,
                "order_number": order.order_number,
                "order_date": order.created_at.isoformat() if order.created_at else None,
                "total": float(order.total) if order.total else 0,
                "status": order.status or "Pending",
                "payment_method": order.payment_method or "Unknown",
                "shipping_method": order.shipping_method or "Unknown",
                "delivery_message": order.delivery_message or "",
                "shipping_address": json.loads(order.shipping_address) if order.shipping_address else {},
                "payment_proof": bool(order.proof_data),
                "proof_data": proof_data,
                "items": [
                    {
                        "product_id": item.product_id,
                        "product_name": item.product_name,
                        "price": float(item.price) if item.price else 0,
                        "quantity": item.quantity or 1,
                        "size": item.size or "M",
                        "image": item.image or ""
                    } for item in order_items
                ]
            })
        
        return jsonify({
            'success': True,
            'orders': orders_data,
            'count': len(orders_data)
        })
        
    except Exception as e:
        print("❌ Get orders with proof error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route("/api/admin/sync-users", methods=["POST"])
def sync_users_to_db():
    try:
        data = request.get_json()
        local_users = data.get("users", [])
        
        synced_count = 0
        for local_user in local_users:
            existing_user = User.query.filter_by(email=local_user.get("email")).first()
            
            if not existing_user:
                new_user = User(
                    name=local_user.get("name", ""),
                    email=local_user.get("email"),
                    password=generate_password_hash(local_user.get("password", "password123"), method='pbkdf2:sha256'),
                    phone=local_user.get("phone", ""),
                    address=local_user.get("address", ""),
                    created_at=datetime.utcnow()
                )
                db.session.add(new_user)
                synced_count += 1
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Synced {synced_count} users to database",
            "synced_count": synced_count
        })
        
    except Exception as e:
        db.session.rollback()
        print("❌ Sync users error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/api/admin/orders/<int:order_id>/status', methods=['PUT'])
def update_order_status(order_id):
    try:
        data = request.get_json()
        new_status = data.get('status')
        
        if not new_status:
            return jsonify({'success': False, 'message': 'Status required'}), 400
        
        order = Order.query.get(order_id)
        if not order:
            return jsonify({'success': False, 'message': 'Order not found'}), 404
        
        order.status = new_status
        order.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Order status updated to {new_status}',
            'order': {
                'id': order.id,
                'order_number': order.order_number,
                'status': order.status
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print("❌ Update order status error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route("/api/admin/products/add", methods=["POST"])
def add_product_directly():
    try:
        data = request.get_json()
        
        required_fields = ['name', 'price', 'category']
        for field in required_fields:
            if not data.get(field):
                return jsonify({"success": False, "message": f"Missing required field: {field}"}), 400
        
        print("🆕 Adding new product directly:", data)
        
        product_id = data.get('id')
        if not product_id:
            last_product = Product.query.order_by(Product.id.desc()).first()
            product_id = last_product.id + 1 if last_product else 1
        
        existing_product = Product.query.filter_by(id=product_id).first()
        if existing_product:
            return jsonify({"success": False, "message": f"Product ID {product_id} already exists"}), 400
        
        new_product = Product(
            id=product_id,
            name=data.get('name'),
            price=float(data.get('price', 0)),
            original_price=float(data.get('originalPrice', data.get('price', 0))),
            category=data.get('category', 'tees'),
            description=data.get('description', ''),
            image_url=data.get('image', ''),
            stock=int(data.get('stock', 10)),
            is_discount=bool(data.get('isDiscount', False)),
            sizes=json.dumps(data.get('sizes', [
                {"size": "S", "available": True},
                {"size": "M", "available": True},
                {"size": "L", "available": True},
                {"size": "XL", "available": True}
            ])),
            created_at=datetime.utcnow()
        )
        
        db.session.add(new_product)
        db.session.commit()
        
        print(f"✅ Product added to database: {new_product.name} (ID: {new_product.id})")
        
        return jsonify({
            "success": True,
            "message": "Product added successfully",
            "product": {
                "id": new_product.id,
                "name": new_product.name,
                "price": new_product.price,
                "category": new_product.category,
                "image_url": new_product.image_url,
                "stock": new_product.stock,
                "is_discount": new_product.is_discount
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print("❌ Add product directly error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({"success": False, "message": f"Failed to add product: {str(e)}"}), 500

@app.route("/api/admin/stats", methods=["GET"])
def get_admin_stats():
    try:
        print("📊 Fetching admin stats...")
        total_users = User.query.count()
        total_products = Product.query.count()
        orders = Order.query.all()
        total_orders = len(orders)
        total_revenue = sum([float(order.total) for order in orders if order.total]) or 0
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        recent_orders = Order.query.filter(Order.created_at >= seven_days_ago).count()
        
        stats = {
            "users": total_users,
            "products": total_products,
            "orders": total_orders,
            "revenue": total_revenue,
            "recent_orders": recent_orders
        }
        
        print(f"✅ Admin stats fetched: {stats}")
        
        return jsonify({
            "success": True,
            "stats": stats
        })
        
    except Exception as e:
        print(f"❌ Get admin stats error: {e}")
        print(f"❌ Traceback: {traceback.format_exc()}")
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/api/test-db")
def test_db():
    try:
        db.session.execute(text("SELECT 1"))
        users_count = User.query.count()
        orders_count = Order.query.count()
        products_count = Product.query.count()
        
        return jsonify({
            "success": True,
            "database": "Connected",
            "users": users_count,
            "orders": orders_count,
            "products": products_count
        })
    except Exception as e:
        print("❌ Test DB error:", e)
        print("❌ Traceback:", traceback.format_exc())
        return jsonify({
            "success": False,
            "database": "Error",
            "message": str(e)
        }), 500

@app.route("/api/health")
def health_check():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.utcnow().isoformat()
        })
    except Exception as e:
        print("❌ Health check error:", e)
        return jsonify({
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500

if __name__ == "__main__":
    print("🚀 DEMESS SERVER RUNNING")
    print("🌐 Frontend served from:", FRONTEND_DIR)
    print("🔗 API Base URL: http://127.0.0.1:5001")
    print("📝 Debug mode: ON")
    
    with app.app_context():
        try:
            db.session.execute(text("SELECT 1"))
            print("✅ Database connected successfully")
            
            users_count = User.query.count()
            orders_count = Order.query.count()
            products_count = Product.query.count()
            
            print(f"📊 Database Stats:")
            print(f"   👥 Users: {users_count}")
            print(f"   📦 Orders: {orders_count}")
            print(f"   🛍️  Products: {products_count}")
            
            admin_user = User.query.filter_by(email='admin@demess.com').first()
            if admin_user:
                print(f"   👑 Admin: {admin_user.email} (ID: {admin_user.id})")
                try:
                    if check_password_hash(admin_user.password, 'admin123'):
                        print("   🔐 Admin password hash: VALID")
                    else:
                        print("   ⚠️ Admin password hash: INVALID (will be fixed on login)")
                except Exception as hash_error:
                    print(f"   ❌ Admin hash error: {hash_error}")
            
            print("\n🔗 Available Endpoints:")
            print("   POST  /api/register")
            print("   POST  /api/login")
            print("   POST  /api/checkout")
            print("   POST  /api/admin/products/sync")
            print("   GET   /api/admin/products")
            print("   DELETE /api/admin/products/<id>")
            print("   GET   /api/admin/orders")
            print("   GET   /api/admin/stats")
            print("   GET   /api/user/orders")
            print("   POST  /api/payment-proof/upload")
            print("   PUT   /api/admin/orders/<id>/status")
            print("   GET   /api/health")
            print("   GET   /api/test-db")
            
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            print("⚠️ Please make sure MySQL is running and demess_db exists")
            print("💡 Run: mysql -u root -e 'CREATE DATABASE IF NOT EXISTS demess_db;'")

    app.run(debug=True, host="0.0.0.0", port=5001)