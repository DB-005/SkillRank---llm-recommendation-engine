import os
import json
from dotenv import load_dotenv
import openai

load_dotenv()

class LLMHandler:
    def __init__(self):
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key or api_key == 'your_api_key_here':
            print("⚠️  Warning: OPENAI_API_KEY not set. LLM features will be limited.")
            self.client = None
        else:
            openai.api_key = api_key
            self.client = True  # Flag to indicate API is configured
    
    def generate_user_profile_analysis(self, user_profile):
        """Generate LLM-powered analysis of user behavior"""
        if not self.client:
            return self._fallback_profile_analysis(user_profile)
        
        try:
            prompt = f"""Analyze this e-commerce user profile and provide a brief, insightful summary (2-3 sentences):

User Profile:
- Total Orders: {user_profile.get('total_orders', 0)}
- Total Spent: ₹{user_profile.get('total_spent', 0):,.0f}
- Average Order Value: ₹{user_profile.get('avg_order_value', 0):,.0f}
- Price Tier: {user_profile.get('price_tier', 'Unknown')}
- Top Categories: {', '.join(list(user_profile.get('top_categories', {}).keys())[:3])}
- Shopping Frequency: {user_profile.get('shopping_frequency', 0):.2f} orders/day

Provide a concise, actionable profile summary that describes their shopping behavior and preferences."""

            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a helpful e-commerce analyst."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=200,
                temperature=0.7
            )
            
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            print(f"LLM Error: {e}")
            return self._fallback_profile_analysis(user_profile)
    
    def generate_recommendation_explanation(self, user_profile, product, reasons):
        """Generate LLM explanation for why a product is recommended"""
        if not self.client:
            return self._fallback_recommendation_explanation(product, reasons)
        
        try:
            reasons_text = "\n".join([f"- {r['text']}" for r in reasons])
            
            prompt = f"""Explain why we're recommending this product to the user (1-2 sentences, conversational tone):

Product: {product['name']}
Price: ₹{product['price']:.0f}
Category: {product.get('category', 'Unknown')}

User Context:
- Spent: ₹{user_profile.get('total_spent', 0):,.0f} total
- Price Tier: {user_profile.get('price_tier', 'Unknown')}
- Interests: {', '.join(list(user_profile.get('top_categories', {}).keys())[:2])}

Match Reasons:
{reasons_text}

Write a compelling, personalized explanation."""

            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a helpful shopping assistant."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=150,
                temperature=0.7
            )
            
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            print(f"LLM Error: {e}")
            return self._fallback_recommendation_explanation(product, reasons)
    
    def parse_natural_language_query(self, query, user_profile=None):
        """Parse natural language query to extract search parameters"""
        if not self.client:
            return self._fallback_query_parsing(query)
        
        try:
            user_context = ""
            if user_profile:
                user_context = f"""
User Context:
- Price Tier: {user_profile.get('price_tier', 'Unknown')}
- Interests: {', '.join(list(user_profile.get('top_categories', {}).keys())[:3])}
"""

            prompt = f"""Parse this e-commerce search query and extract structured information. Return ONLY valid JSON.

Query: "{query}"
{user_context}

Extract:
1. product_type: What product category (e.g., "laptop", "headphones", "watch")
2. use_case: What is it for (e.g., "programming", "gaming", "fitness")
3. max_budget: Maximum price in rupees (extract number, null if not mentioned)
4. keywords: List of key search terms
5. intent: "purchase", "gift", "browse", or "compare"

Return ONLY this JSON format:
{{"product_type": "...", "use_case": "...", "max_budget": 60000, "keywords": [...], "intent": "..."}}"""

            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a JSON-only response bot. Output only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=300,
                temperature=0.3
            )
            
            response_text = response.choices[0].message.content.strip()
            
            # Extract JSON from response
            if '{' in response_text and '}' in response_text:
                json_start = response_text.index('{')
                json_end = response_text.rindex('}') + 1
                json_str = response_text[json_start:json_end]
                parsed = json.loads(json_str)
                return parsed
            
            return self._fallback_query_parsing(query)
        
        except Exception as e:
            print(f"LLM Error: {e}")
            return self._fallback_query_parsing(query)
    
    def generate_cold_start_suggestions(self, query):
        """Generate suggestions for new users"""
        if not self.client:
            return self._fallback_cold_start(query)
        
        try:
            prompt = f"""A new user with no purchase history asked: "{query}"

Generate 3-4 helpful follow-up questions to better understand their needs (return as JSON array):

Example format:
["What's your budget range?", "Is this for personal use or a gift?", ...]

Return ONLY the JSON array of questions."""

            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a JSON-only response bot. Output only valid JSON arrays."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=200,
                temperature=0.7
            )
            
            response_text = response.choices[0].message.content.strip()
            
            # Extract JSON array
            if '[' in response_text and ']' in response_text:
                json_start = response_text.index('[')
                json_end = response_text.rindex(']') + 1
                json_str = response_text[json_start:json_end]
                suggestions = json.loads(json_str)
                return suggestions
            
            return self._fallback_cold_start(query)
        
        except Exception as e:
            print(f"LLM Error: {e}")
            return self._fallback_cold_start(query)
    
    # Fallback methods when LLM is not available
    
    def _fallback_profile_analysis(self, user_profile):
        """Simple rule-based profile analysis"""
        total_spent = user_profile.get('total_spent', 0)
        total_orders = user_profile.get('total_orders', 0)
        price_tier = user_profile.get('price_tier', 'Unknown')
        top_cats = list(user_profile.get('top_categories', {}).keys())[:2]
        
        analysis = f"Active shopper with {total_orders} orders totaling ₹{total_spent:,.0f}. "
        analysis += f"{price_tier} buyer "
        
        if top_cats:
            analysis += f"with strong interest in {' and '.join(top_cats)}. "
        
        if user_profile.get('shopping_frequency', 0) > 0.1:
            analysis += "Shops frequently and consistently."
        else:
            analysis += "Occasional buyer, waits for the right products."
        
        return analysis
    
    def _fallback_recommendation_explanation(self, product, reasons):
        """Simple rule-based explanation"""
        reason_texts = [r['text'] for r in reasons[:2]]
        
        explanation = f"We recommend {product['name']} (₹{product['price']:.0f}) because "
        explanation += ' and '.join(reason_texts).lower() + "."
        
        return explanation
    
    def _fallback_query_parsing(self, query):
        """Simple keyword-based query parsing"""
        query_lower = query.lower()
        
        # Extract budget
        max_budget = None
        import re
        budget_match = re.search(r'(\d+)k', query_lower)
        if budget_match:
            max_budget = int(budget_match.group(1)) * 1000
        else:
            budget_match = re.search(r'(\d+)', query_lower)
            if budget_match:
                max_budget = int(budget_match.group(1))
        
        # Detect intent
        intent = "browse"
        if "gift" in query_lower:
            intent = "gift"
        elif "buy" in query_lower or "purchase" in query_lower:
            intent = "purchase"
        elif "compare" in query_lower:
            intent = "compare"
        
        # Extract keywords
        keywords = [w for w in query.split() if len(w) > 3]
        
        return {
            "product_type": keywords[0] if keywords else "product",
            "use_case": None,
            "max_budget": max_budget,
            "keywords": keywords[:5],
            "intent": intent
        }
    
    def _fallback_cold_start(self, query):
        """Simple cold start suggestions"""
        return [
            "What's your budget range?",
            "Is this for yourself or a gift?",
            "Do you have any brand preferences?",
            "What features are most important to you?"
        ]

if __name__ == '__main__':
    # Test the LLM handler
    handler = LLMHandler()
    
    # Test query parsing
    query = "Show me laptops good for programming under 60k"
    print(f"Query: {query}")
    parsed = handler.parse_natural_language_query(query)
    print(f"Parsed: {json.dumps(parsed, indent=2)}")
    
    # Test cold start
    cold_query = "Gift for gamer friend"
    print(f"\nCold Start Query: {cold_query}")
    suggestions = handler.generate_cold_start_suggestions(cold_query)
    print(f"Suggestions: {suggestions}")