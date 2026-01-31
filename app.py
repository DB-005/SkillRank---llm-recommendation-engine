from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
import os
from data_processor import DataProcessor
from recommender import RecommendationEngine
from llm_handler import LLMHandler
from pymongo import MongoClient
import time

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Configuration
MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('DB_NAME', 'recommendation_engine')

# Initialize components with enhanced versions
data_processor = DataProcessor(MONGO_URI, DB_NAME)
recommender = RecommendationEngine(MONGO_URI, DB_NAME)
llm_handler = LLMHandler()

# MongoDB client
client = MongoClient(MONGO_URI)
db = client[DB_NAME]

@app.route('/')
def index():
    """Serve the main dashboard"""
    return render_template('index.html')

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get database statistics"""
    try:
        stats = data_processor.get_stats()
        return jsonify({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/process_data', methods=['POST'])
def process_data():
    """Process Kaggle dataset (one-time setup)"""
    try:
        data = request.json
        file_path = data.get('file_path', 'data/online_retail_II.csv')
        
        if not os.path.exists(file_path):
            return jsonify({
                'success': False,
                'error': f'File not found: {file_path}'
            }), 404
        
        # Process data
        result = data_processor.process_kaggle_data(file_path)
        
        return jsonify({
            'success': True,
            'result': result
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/users', methods=['GET'])
def get_users():
    """Get list of users"""
    try:
        limit = int(request.args.get('limit', 50))
        
        users = list(db['users'].find(
            {},
            {'user_id': 1, 'total_orders': 1, 'total_spent': 1, 'price_tier': 1, '_id': 0}
        ).sort('total_spent', -1).limit(limit))
        
        return jsonify({
            'success': True,
            'users': users
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/user/<int:user_id>', methods=['GET'])
def get_user_profile(user_id):
    """Get detailed user profile with ENHANCED LLM analysis"""
    try:
        start_time = time.time()
        
        # Get user profile
        user = db['users'].find_one({'user_id': user_id}, {'_id': 0})
        
        if not user:
            return jsonify({
                'success': False,
                'error': 'User not found'
            }), 404
        
        # Generate ENHANCED LLM analysis (with rich personality insights)
        llm_analysis = llm_handler.generate_user_profile_analysis(user)
        
        # Get recent transactions
        recent_txns = list(db['transactions'].find(
            {'user_id': user_id}
        ).sort('date', -1).limit(10))
        
        # Convert ObjectId to string for JSON serialization
        for txn in recent_txns:
            txn['_id'] = str(txn['_id'])
            if hasattr(txn.get('date'), 'isoformat'):
                txn['date'] = txn['date'].isoformat()
        
        processing_time = (time.time() - start_time) * 1000
        
        return jsonify({
            'success': True,
            'user': user,
            'llm_analysis': llm_analysis,
            'recent_transactions': recent_txns,
            'processing_time_ms': processing_time
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/recommendations/<int:user_id>', methods=['GET'])
def get_recommendations(user_id):
    """Get ENHANCED personalized recommendations"""
    try:
        start_time = time.time()
        
        top_n = int(request.args.get('top_n', 10))
        diversity = float(request.args.get('diversity', 0.3))
        
        # Get user profile
        user = db['users'].find_one({'user_id': user_id}, {'_id': 0})
        
        if not user:
            return jsonify({
                'success': False,
                'error': 'User not found'
            }), 404
        
        # Generate ENHANCED recommendations with hybrid filtering
        recs = recommender.get_recommendations(user_id, top_n=top_n, diversity_weight=diversity)
        
        # Add ENHANCED LLM explanations to ALL recommendations (not just top 5)
        for rec in recs:
            explanation = llm_handler.generate_recommendation_explanation(
                user, rec, rec.get('reasons', [])
            )
            rec['llm_explanation'] = explanation
        
        # Generate bundle suggestions for top recommendation
        bundles = []
        if recs:
            top_product = recs[0]
            bundle_suggestions = llm_handler.generate_bundle_suggestions(user, top_product)
            bundles = bundle_suggestions
        
        processing_time = (time.time() - start_time) * 1000
        
        return jsonify({
            'success': True,
            'recommendations': recs,
            'bundle_suggestions': bundles,
            'processing_time_ms': processing_time
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/search', methods=['POST'])
def natural_language_search():
    """Handle natural language queries with ENHANCED parsing"""
    try:
        start_time = time.time()
        
        data = request.json
        query = data.get('query', '')
        user_id = data.get('user_id')
        
        if not query:
            return jsonify({
                'success': False,
                'error': 'Query is required'
            }), 400
        
        # Get user profile if provided
        user_profile = None
        if user_id:
            user_profile = db['users'].find_one({'user_id': user_id}, {'_id': 0})
        
        # Parse query using ENHANCED LLM (with deep understanding)
        parsed_query = llm_handler.parse_natural_language_query(query, user_profile)
        
        # Search products with enhanced filters
        results = recommender.search_products(
            query=parsed_query.get('product_type', ''),
            category=parsed_query.get('product_type'),
            max_price=parsed_query.get('max_budget'),
            min_price=parsed_query.get('min_budget'),
            top_n=15
        )
        
        # Apply LLM-based re-ranking for better relevance
        if user_profile and results:
            results = llm_handler.refine_search_results(query, results, user_profile)
        
        # Add ENHANCED LLM explanations for top results
        if user_profile and results:
            for result in results[:5]:
                # Create reasons based on search context
                search_reasons = [{
                    'type': 'search_match',
                    'text': f"Matches your search for '{query}'",
                    'strength': 'strong',
                    'icon': '🔍'
                }]
                
                explanation = llm_handler.generate_recommendation_explanation(
                    user_profile,
                    result,
                    search_reasons
                )
                result['llm_explanation'] = explanation
        
        processing_time = (time.time() - start_time) * 1000
        
        return jsonify({
            'success': True,
            'query': query,
            'parsed_query': parsed_query,
            'results': results,
            'processing_time_ms': processing_time
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/cold_start', methods=['POST'])
def cold_start():
    """Handle cold start with ENHANCED suggestions"""
    try:
        start_time = time.time()
        
        data = request.json
        query = data.get('query', '')
        
        if not query:
            return jsonify({
                'success': False,
                'error': 'Query is required'
            }), 400
        
        # Parse query with ENHANCED understanding
        parsed_query = llm_handler.parse_natural_language_query(query)
        
        # Get products based on parsed query
        if parsed_query.get('product_type'):
            products = recommender.get_category_recommendations(
                parsed_query['product_type'],
                top_n=12
            )
        else:
            products = recommender.get_popular_products(top_n=12)
        
        # Generate ENHANCED follow-up suggestions (context-aware)
        suggestions = llm_handler.generate_cold_start_suggestions(query)
        
        processing_time = (time.time() - start_time) * 1000
        
        return jsonify({
            'success': True,
            'query': query,
            'parsed_query': parsed_query,
            'products': products,
            'suggestions': suggestions,
            'processing_time_ms': processing_time
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/trending', methods=['GET'])
def get_trending():
    """Get trending/popular products"""
    try:
        limit = int(request.args.get('limit', 10))
        
        products = recommender.get_popular_products(top_n=limit)
        
        return jsonify({
            'success': True,
            'products': products
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/categories', methods=['GET'])
def get_categories():
    """Get all product categories with counts"""
    try:
        categories = db['products'].distinct('category')
        
        # Get category counts
        category_counts = []
        for category in categories[:30]:  # Limit to top 30
            count = db['products'].count_documents({'category': category})
            if count > 0:
                category_counts.append({
                    'category': category,
                    'count': count
                })
        
        # Sort by count
        category_counts.sort(key=lambda x: x['count'], reverse=True)
        
        return jsonify({
            'success': True,
            'categories': category_counts
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/similar/<int:product_id>', methods=['GET'])
def get_similar_products(product_id):
    """Get similar products (content-based)"""
    try:
        # Get the product
        product = db['products'].find_one({'product_id': product_id})
        
        if not product:
            return jsonify({
                'success': False,
                'error': 'Product not found'
            }), 404
        
        # Find similar products in same category
        similar = list(db['products'].find({
            'category': product['category'],
            'product_id': {'$ne': product_id}
        }).sort('popularity_score', -1).limit(10))
        
        results = []
        for p in similar:
            results.append({
                'product_id': p['product_id'],
                'name': p['name'],
                'price': p['avg_price'],
                'category': p.get('category', 'Unknown'),
                'popularity_score': p.get('popularity_score', 0)
            })
        
        return jsonify({
            'success': True,
            'similar_products': results
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

if __name__ == '__main__':
    print("=" * 70)
    print("🚀 ENHANCED LLM Recommendation Engine")
    print("=" * 70)
    print(f"📊 Database: {DB_NAME}")
    print(f"🔗 MongoDB: {MONGO_URI}")
    print("\n✨ Enhanced Features:")
    print("  • Advanced hybrid filtering (collaborative + content + context)")
    print("  • Deep LLM-powered personalization")
    print("  • Diversity injection & exploration")
    print("  • Rich recommendation explanations")
    print("  • Context-aware query understanding")
    print("  • Bundle suggestions")
    print("\n🌐 API Endpoints:")
    print("  GET  /                              - Dashboard")
    print("  GET  /api/stats                     - Database stats")
    print("  POST /api/process_data              - Process Kaggle dataset")
    print("  GET  /api/users                     - List users")
    print("  GET  /api/user/<user_id>            - Enhanced user profile")
    print("  GET  /api/recommendations/<user_id> - Enhanced recommendations")
    print("  POST /api/search                    - Advanced NL search")
    print("  POST /api/cold_start                - Smart cold start")
    print("  GET  /api/trending                  - Trending products")
    print("  GET  /api/categories                - Product categories")
    print("  GET  /api/similar/<product_id>      - Similar products")
    print("\n🌍 Server: http://localhost:5000")
    print("=" * 70)
    
    app.run(debug=True, host='0.0.0.0', port=5000)