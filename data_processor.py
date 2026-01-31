import pandas as pd
import numpy as np
from pymongo import MongoClient, ASCENDING, DESCENDING
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from collections import defaultdict
import os
from datetime import datetime
from dotenv import load_dotenv 

class DataProcessor:
    def __init__(self, mongo_uri, db_name):
        try:
            import certifi
            ca_file = certifi.where()
        except:
            ca_file = None
        
        # Try multiple connection methods
        try:
            if ca_file:
                self.client = MongoClient(mongo_uri, tlsCAFile=ca_file)
            else:
                self.client = MongoClient(
                    mongo_uri,
                    tls=True,
                    tlsAllowInvalidCertificates=True
                )
            
            # Test connection
            self.client.admin.command('ping')
            print("✅ MongoDB connection successful!")
            
        except Exception as e:
            print(f"❌ Connection error: {e}")
            raise
        
        self.db = self.client[db_name]
        
        # Collections
        self.users_col = self.db['users']
        self.products_col = self.db['products']
        self.transactions_col = self.db['transactions']
        
    def process_kaggle_data(self, file_path):
        """Process the Online Retail II dataset from Kaggle"""
        print("📊 Loading data from CSV...")
        
        # Read the Excel/CSV file
        if file_path.endswith('.xlsx'):
            df = pd.read_excel(file_path, engine='openpyxl')
        else:
            df = pd.read_csv(file_path, encoding='ISO-8859-1')
        
        # FORCE InvoiceDate to datetime
        df['InvoiceDate'] = pd.to_datetime(df['InvoiceDate'], errors='coerce')

        # Drop rows where date could not be parsed
        df = df.dropna(subset=['InvoiceDate'])

        
        print(f"✅ Loaded {len(df)} transactions")
        
        # Clean data
        df = df.dropna(subset=['Customer ID', 'Description'])
        df['Customer ID'] = df['Customer ID'].astype(int)
        df = df[df['Quantity'] > 0]
        df = df[df['Price'] > 0]
        
        print(f"✅ Cleaned to {len(df)} valid transactions")
        
        # Process transactions
        #self._process_transactions(df)
        
        # Build user profiles
        self._build_user_profiles(df)
        
        # Build product catalog
        self._build_product_catalog(df)
        
        # Create indexes for performance
        self._create_indexes()
        
        print("✅ Data processing complete!")
        
        return {
            'total_transactions': len(df),
            'total_users': df['Customer ID'].nunique(),
            'total_products': df['StockCode'].nunique()
        }
    
    def _process_transactions(self, df):
        """Store transactions in MongoDB"""
        print("💾 Processing transactions...")
        
        # Clear existing data
        self.transactions_col.delete_many({})
        
        transactions = []
        for idx, row in df.iterrows():
            transaction = {
                'invoice': str(row.get('Invoice', '')),
                'user_id': int(row['Customer ID']),
                'product_id': str(row['StockCode']),
                'description': str(row['Description']),
                'quantity': int(row['Quantity']),
                'price': float(row['Price']),
                'total': float(row['Quantity'] * row['Price']),
                'date': row.get('InvoiceDate', datetime.now()),
                'country': str(row.get('Country', 'Unknown'))
            }
            transactions.append(transaction)
            
            # Batch insert for performance
            if len(transactions) >= 10000:
                self.transactions_col.insert_many(transactions)
                transactions = []
                print(f"  Inserted {idx + 1} transactions...")
        
        # Insert remaining
        if transactions:
            self.transactions_col.insert_many(transactions)
        
        print(f"✅ Stored {self.transactions_col.count_documents({})} transactions")
    
    def _build_user_profiles(self, df):
        """Build comprehensive user profiles"""
        print("👤 Building user profiles...")
        
        # Clear existing
        self.users_col.delete_many({})
        
        user_profiles = []
        
        for user_id, user_data in df.groupby('Customer ID'):

            print("InvoiceDate dtype:", user_data['InvoiceDate'].dtype)
            
            # Calculate statistics
            total_orders = user_data['Invoice'].nunique()
            total_spent = (user_data['Quantity'] * user_data['Price']).sum()
            avg_order_value = total_spent / total_orders if total_orders > 0 else 0
            
            # Top categories (using first word of description as category)
            categories = user_data['Description'].apply(lambda x: str(x).split()[0] if pd.notna(x) else 'Unknown')
            category_counts = categories.value_counts().to_dict()
            top_categories = dict(list(category_counts.items())[:5])
            
            # Price preference
            avg_price = user_data['Price'].mean()
            price_tier = 'Budget' if avg_price < 10 else 'Mid-range' if avg_price < 50 else 'Premium'
            
            # Shopping frequency
            dates = user_data['InvoiceDate'].dropna()

            if len(dates) > 1:
                date_range = (dates.max() - dates.min()).days
            else:
                date_range = 1

            frequency = total_orders / max(date_range, 1) if date_range > 0 else 0
            
            # Most purchased products
            top_products = user_data.groupby('StockCode')['Quantity'].sum().nlargest(10).to_dict()
            
            profile = {
                'user_id': int(user_id),
                'total_orders': int(total_orders),
                'total_spent': float(total_spent),
                'avg_order_value': float(avg_order_value),
                'avg_price': float(avg_price),
                'price_tier': price_tier,
                'top_categories': top_categories,
                'top_products': {str(k): int(v) for k, v in top_products.items()},
                'shopping_frequency': float(frequency),
                'country': user_data['Country'].mode()[0] if len(user_data) > 0 else 'Unknown',
                'last_purchase': user_data['InvoiceDate'].max(),
                'total_items': int(user_data['Quantity'].sum())
            }
            
            user_profiles.append(profile)
        
        self.users_col.insert_many(user_profiles)
        print(f"✅ Created {len(user_profiles)} user profiles")
    
    def _build_product_catalog(self, df):
        """Build product catalog with embeddings"""
        print("🛍️  Building product catalog...")
        
        # Clear existing
        self.products_col.delete_many({})
        
        products = []
        
        # Group by product
        product_groups = df.groupby('StockCode').agg({
            'Description': 'first',
            'Price': 'mean',
            'Quantity': 'sum',
            'Customer ID': 'nunique'
        }).reset_index()
        
        for idx, row in product_groups.iterrows():
            product = {
                'product_id': str(row['StockCode']),
                'name': str(row['Description']),
                'avg_price': float(row['Price']),
                'total_sold': int(row['Quantity']),
                'unique_buyers': int(row['Customer ID']),
                'popularity_score': float(row['Customer ID'] * row['Quantity']),
                # Extract category (first word)
                'category': str(row['Description']).split()[0] if pd.notna(row['Description']) else 'Unknown'
            }
            products.append(product)
        
        self.products_col.insert_many(products)
        print(f"✅ Created {len(products)} product entries")
        
        # Generate simple embeddings (TF-IDF on descriptions)
        self._generate_embeddings()
    
    def _generate_embeddings(self):
        """Generate TF-IDF embeddings for products"""
        print("🧠 Generating product embeddings...")
        
        products = list(self.products_col.find({}))
        descriptions = [p['name'] for p in products]
        
        # Create TF-IDF vectors
        vectorizer = TfidfVectorizer(max_features=100, stop_words='english')
        
        try:
            tfidf_matrix = vectorizer.fit_transform(descriptions)
            
            # Store embeddings
            for i, product in enumerate(products):
                embedding = tfidf_matrix[i].toarray()[0].tolist()
                self.products_col.update_one(
                    {'product_id': product['product_id']},
                    {'$set': {'embedding': embedding}}
                )
            
            print("✅ Generated embeddings for all products")
        except Exception as e:
            print(f"⚠️  Embedding generation skipped: {e}")
    
    def _create_indexes(self):
        """Create database indexes for performance"""
        print("⚡ Creating database indexes...")
        
        # User indexes
        self.users_col.create_index([('user_id', ASCENDING)], unique=True)
        self.users_col.create_index([('total_spent', DESCENDING)])
        
        # Product indexes
        self.products_col.create_index([('product_id', ASCENDING)], unique=True)
        self.products_col.create_index([('popularity_score', DESCENDING)])
        self.products_col.create_index([('category', ASCENDING)])
        
        # Transaction indexes
        self.transactions_col.create_index([('user_id', ASCENDING)])
        self.transactions_col.create_index([('product_id', ASCENDING)])
        self.transactions_col.create_index([('date', DESCENDING)])
        
        print("✅ Indexes created!")
    
    def get_stats(self):
        """Get database statistics"""
        return {
            'total_users': self.users_col.count_documents({}),
            'total_products': self.products_col.count_documents({}),
            'total_transactions': self.transactions_col.count_documents({})
        }

if __name__ == '__main__':
    # Load environment variables from .env file
    load_dotenv()
    
    # Get MongoDB URI from environment
    mongo_uri = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
    db_name = os.getenv('DB_NAME', 'recommendation_engine')
    
    print(f"🔗 Connecting to MongoDB Atlas...")
    print(f"📊 Database: {db_name}")
    
    # Test the processor with environment variables
    processor = DataProcessor(mongo_uri, db_name)
    
    # Process data (update path to your Kaggle dataset)
    data_path = 'data/online_retail_II.csv'  # or .csv
    
    if os.path.exists(data_path):
        print(f"✅ Found data file: {os.path.abspath(data_path)}")
        stats = processor.process_kaggle_data(data_path)
        print("\n📊 Processing Complete:")
        print(f"  Transactions: {stats['total_transactions']:,}")
        print(f"  Users: {stats['total_users']:,}")
        print(f"  Products: {stats['total_products']:,}")
    else:
        print(f"❌ Data file not found: {data_path}")
        print(f"📂 Current directory: {os.getcwd()}")
        print("📥 Download from: https://www.kaggle.com/datasets/mashlyn/online-retail-ii-uci")