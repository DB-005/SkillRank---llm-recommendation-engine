import numpy as np
from pymongo import MongoClient
from collections import defaultdict
from datetime import datetime, timedelta
import random

class RecommendationEngine:
    def __init__(self, mongo_uri, db_name):
        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]
        
        self.users_col = self.db['users']
        self.products_col = self.db['products']
        self.transactions_col = self.db['transactions']
    
    def get_recommendations(self, user_id, top_n=10):
        """
        Generate hybrid recommendations for a user
        Combines collaborative filtering + content-based + popularity
        """
        # Get user profile
        user = self.users_col.find_one({'user_id': user_id})
        
        if not user:
            return self.get_popular_products(top_n)
        
        # Get user's purchase history
        user_products = set(user.get('top_products', {}).keys())
        
        # 1. Collaborative Filtering (50% weight)
        collab_recs = self._collaborative_filtering(user_id, user_products)
        
        # 2. Content-Based Filtering (30% weight)
        content_recs = self._content_based_filtering(user, user_products)
        
        # 3. Trending/Popular (20% weight)
        popular_recs = self._get_trending_products(user_products)
        
        # Combine recommendations with weighted scoring
        combined_scores = defaultdict(float)
        
        for product_id, score in collab_recs:
            combined_scores[product_id] += score * 0.5
        
        for product_id, score in content_recs:
            combined_scores[product_id] += score * 0.3
        
        for product_id, score in popular_recs:
            combined_scores[product_id] += score * 0.2
        
        # Sort by combined score
        sorted_recs = sorted(combined_scores.items(), key=lambda x: x[1], reverse=True)
        
        # Get product details and add recommendation reasons
        recommendations = []
        for product_id, score in sorted_recs[:top_n]:
            product = self.products_col.find_one({'product_id': product_id})
            if product:
                reasons = self._generate_reasons(user, product, user_products)
                recommendations.append({
                    'product_id': product_id,
                    'name': product['name'],
                    'price': product['avg_price'],
                    'category': product.get('category', 'Unknown'),
                    'popularity_score': product.get('popularity_score', 0),
                    'recommendation_score': float(score),
                    'reasons': reasons
                })
        
        return recommendations
    
    def _collaborative_filtering(self, user_id, user_products, top_n=20):
        """Find products bought by similar users"""
        # Get user's transactions
        user_txns = list(self.transactions_col.find({'user_id': user_id}))
        user_product_set = set([t['product_id'] for t in user_txns])
        
        # Find other users who bought similar products
        similar_users = defaultdict(int)
        
        for product_id in user_product_set:
            # Find other users who bought this product
            other_buyers = self.transactions_col.find(
                {'product_id': product_id, 'user_id': {'$ne': user_id}}
            ).distinct('user_id')
            
            for other_user_id in other_buyers[:50]:  # Limit for performance
                similar_users[other_user_id] += 1
        
        # Get top similar users
        top_similar_users = sorted(similar_users.items(), key=lambda x: x[1], reverse=True)[:10]
        
        # Get products bought by similar users
        recommended_products = defaultdict(float)
        
        for similar_user_id, similarity in top_similar_users:
            similar_user_txns = list(self.transactions_col.find({'user_id': similar_user_id}))
            
            for txn in similar_user_txns:
                product_id = txn['product_id']
                if product_id not in user_products:
                    # Score based on similarity and quantity
                    score = similarity * txn['quantity']
                    recommended_products[product_id] += score
        
        # Normalize scores
        max_score = max(recommended_products.values()) if recommended_products else 1
        normalized = [(pid, score / max_score) for pid, score in recommended_products.items()]
        
        return sorted(normalized, key=lambda x: x[1], reverse=True)[:top_n]
    
    def _content_based_filtering(self, user, user_products, top_n=20):
        """Recommend products similar to user's preferences"""
        # Get user's preferred categories
        top_categories = user.get('top_categories', {})
        
        if not top_categories:
            return []
        
        # Find products in preferred categories
        category_products = defaultdict(float)
        
        for category, count in top_categories.items():
            products = list(self.products_col.find({'category': category}))
            
            for product in products:
                product_id = product['product_id']
                if product_id not in user_products:
                    # Score based on category preference and popularity
                    score = count * product.get('popularity_score', 0)
                    category_products[product_id] = max(category_products[product_id], score)
        
        # Normalize scores
        max_score = max(category_products.values()) if category_products else 1
        normalized = [(pid, score / max_score) for pid, score in category_products.items()]
        
        return sorted(normalized, key=lambda x: x[1], reverse=True)[:top_n]
    
    def _get_trending_products(self, exclude_products, top_n=20):
        """Get trending/popular products"""
        products = list(self.products_col.find(
            {'product_id': {'$nin': list(exclude_products)}}
        ).sort('popularity_score', -1).limit(top_n))
        
        max_score = products[0]['popularity_score'] if products else 1
        
        return [(p['product_id'], p['popularity_score'] / max_score) for p in products]
    
    def _generate_reasons(self, user, product, user_products):
        """Generate reasons why this product is recommended"""
        reasons = []
        
        # Category match
        if product.get('category') in user.get('top_categories', {}):
            reasons.append({
                'type': 'category_match',
                'text': f"Matches your interest in {product.get('category')}"
            })
        
        # Price match
        user_avg_price = user.get('avg_price', 0)
        product_price = product.get('avg_price', 0)
        
        if abs(product_price - user_avg_price) / max(user_avg_price, 1) < 0.3:
            reasons.append({
                'type': 'price_match',
                'text': f"Within your typical price range (₹{user_avg_price:.0f})"
            })
        
        # Popularity
        if product.get('popularity_score', 0) > 1000:
            reasons.append({
                'type': 'popular',
                'text': f"Popular item ({product.get('unique_buyers', 0)} buyers)"
            })
        
        # Similar users
        reasons.append({
            'type': 'collaborative',
            'text': "Similar users frequently bought this"
        })
        
        return reasons[:3]  # Top 3 reasons
    
    def get_popular_products(self, top_n=10):
        """Get most popular products (for cold start)"""
        products = list(self.products_col.find({}).sort('popularity_score', -1).limit(top_n))
        
        recommendations = []
        for product in products:
            recommendations.append({
                'product_id': product['product_id'],
                'name': product['name'],
                'price': product['avg_price'],
                'category': product.get('category', 'Unknown'),
                'popularity_score': product.get('popularity_score', 0),
                'recommendation_score': 1.0,
                'reasons': [{
                    'type': 'popular',
                    'text': f"Top seller with {product.get('unique_buyers', 0)} buyers"
                }]
            })
        
        return recommendations
    
    def search_products(self, query, category=None, max_price=None, top_n=10):
        """Search products with filters"""
        filters = {}
        
        # Category filter
        if category:
            filters['category'] = {'$regex': category, '$options': 'i'}
        
        # Price filter
        if max_price:
            filters['avg_price'] = {'$lte': max_price}
        
        # Text search in name
        if query:
            filters['name'] = {'$regex': query, '$options': 'i'}
        
        products = list(self.products_col.find(filters).sort('popularity_score', -1).limit(top_n))
        
        results = []
        for product in products:
            results.append({
                'product_id': product['product_id'],
                'name': product['name'],
                'price': product['avg_price'],
                'category': product.get('category', 'Unknown'),
                'popularity_score': product.get('popularity_score', 0)
            })
        
        return results
    
    def get_category_recommendations(self, category, user_id=None, top_n=10):
        """Get recommendations within a specific category"""
        filters = {'category': {'$regex': category, '$options': 'i'}}
        
        # Exclude user's already purchased products
        if user_id:
            user = self.users_col.find_one({'user_id': user_id})
            if user:
                exclude = list(user.get('top_products', {}).keys())
                filters['product_id'] = {'$nin': exclude}
        
        products = list(self.products_col.find(filters).sort('popularity_score', -1).limit(top_n))
        
        results = []
        for product in products:
            results.append({
                'product_id': product['product_id'],
                'name': product['name'],
                'price': product['avg_price'],
                'category': product.get('category', 'Unknown'),
                'popularity_score': product.get('popularity_score', 0)
            })
        
        return results

if __name__ == '__main__':
    # Test the recommender
    engine = RecommendationEngine('mongodb://localhost:27017/', 'recommendation_engine')
    
    # Get a sample user
    sample_user = engine.users_col.find_one({})
    
    if sample_user:
        user_id = sample_user['user_id']
        print(f"🎯 Testing recommendations for User {user_id}")
        
        recs = engine.get_recommendations(user_id, top_n=5)
        
        print("\n📦 Top 5 Recommendations:")
        for i, rec in enumerate(recs, 1):
            print(f"\n{i}. {rec['name']}")
            print(f"   Price: ₹{rec['price']:.2f}")
            print(f"   Score: {rec['recommendation_score']:.3f}")
            print(f"   Reasons:")
            for reason in rec['reasons']:
                print(f"     - {reason['text']}")
    else:
        print("❌ No users found. Please run data_processor.py first.")