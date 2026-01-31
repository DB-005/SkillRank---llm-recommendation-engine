// API Base URL
const API_BASE = window.location.origin;

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    loadStats();
    loadTrending();
});

// Tab switching
function showTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });
    
    // Remove active from all buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    
    // Show selected tab
    document.getElementById(tabName).classList.add('active');
    
    // Add active to clicked button
    event.target.classList.add('active');
}

// Load database stats
async function loadStats() {
    try {
        const response = await fetch(`${API_BASE}/api/stats`);
        const data = await response.json();
        
        if (data.success) {
            document.getElementById('totalUsers').textContent = data.stats.total_users.toLocaleString();
            document.getElementById('totalProducts').textContent = data.stats.total_products.toLocaleString();
            document.getElementById('totalTransactions').textContent = data.stats.total_transactions.toLocaleString();
        }
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// Load random user
async function loadRandomUser() {
    try {
        const response = await fetch(`${API_BASE}/api/users?limit=100`);
        const data = await response.json();
        
        if (data.success && data.users.length > 0) {
            const randomUser = data.users[Math.floor(Math.random() * data.users.length)];
            document.getElementById('userIdInput').value = randomUser.user_id;
            loadUserProfile();
        }
    } catch (error) {
        console.error('Error loading random user:', error);
        alert('Error loading random user');
    }
}

// Load user profile
async function loadUserProfile() {
    const userId = document.getElementById('userIdInput').value;
    
    if (!userId) {
        alert('Please enter a user ID');
        return;
    }
    
    try {
        // Show loading
        document.getElementById('profileCard').innerHTML = '<div class="loading">Loading profile</div>';
        document.getElementById('llmAnalysis').innerHTML = '<div class="loading">Generating AI analysis</div>';
        document.getElementById('recommendationsGrid').innerHTML = '<div class="loading">Generating recommendations</div>';
        document.getElementById('userProfileSection').style.display = 'block';
        
        // Load profile
        const profileResponse = await fetch(`${API_BASE}/api/user/${userId}`);
        const profileData = await profileResponse.json();
        
        if (!profileData.success) {
            alert(profileData.error || 'User not found');
            document.getElementById('userProfileSection').style.display = 'none';
            return;
        }
        
        // Display profile
        displayUserProfile(profileData.user);
        
        // Display LLM analysis
        document.getElementById('llmAnalysis').innerHTML = profileData.llm_analysis;
        
        // Load recommendations
        const recResponse = await fetch(`${API_BASE}/api/recommendations/${userId}?top_n=10`);
        const recData = await recResponse.json();
        
        if (recData.success) {
            displayRecommendations(recData.recommendations, 'recommendationsGrid');
            
            // Show performance
            const perfTime = recData.processing_time_ms.toFixed(0);
            document.getElementById('recPerformance').innerHTML = `⚡ Generated in ${perfTime}ms`;
            document.getElementById('recPerformance').style.background = perfTime < 500 ? '#4caf50' : '#ff9800';
        }
        
    } catch (error) {
        console.error('Error loading user profile:', error);
        alert('Error loading user profile');
    }
}

// Display user profile
function displayUserProfile(user) {
    const topCategories = Object.entries(user.top_categories || {})
        .slice(0, 3)
        .map(([cat, count]) => cat)
        .join(', ');
    
    const html = `
        <div class="profile-item">
            <div class="profile-label">User ID</div>
            <div class="profile-value">#${user.user_id}</div>
        </div>
        <div class="profile-item">
            <div class="profile-label">Total Orders</div>
            <div class="profile-value">${user.total_orders}</div>
        </div>
        <div class="profile-item">
            <div class="profile-label">Total Spent</div>
            <div class="profile-value">₹${user.total_spent.toLocaleString('en-IN', {maximumFractionDigits: 0})}</div>
        </div>
        <div class="profile-item">
            <div class="profile-label">Avg Order Value</div>
            <div class="profile-value">₹${user.avg_order_value.toLocaleString('en-IN', {maximumFractionDigits: 0})}</div>
        </div>
        <div class="profile-item">
            <div class="profile-label">Price Tier</div>
            <div class="profile-value">${user.price_tier}</div>
        </div>
        <div class="profile-item">
            <div class="profile-label">Top Categories</div>
            <div class="profile-value" style="font-size:0.9em;">${topCategories || 'N/A'}</div>
        </div>
    `;
    
    document.getElementById('profileCard').innerHTML = html;
}

// Display recommendations
function displayRecommendations(recommendations, containerId) {
    if (!recommendations || recommendations.length === 0) {
        document.getElementById(containerId).innerHTML = '<p>No recommendations available.</p>';
        return;
    }
    
    let html = '';
    
    recommendations.forEach((rec, index) => {
        const reasons = rec.reasons || [];
        const reasonsHtml = reasons.map(r => `
            <div class="reason-item">${r.text}</div>
        `).join('');
        
        const llmExplanation = rec.llm_explanation ? `
            <div class="rec-llm">
                <strong>🤖 AI Insight:</strong> ${rec.llm_explanation}
            </div>
        ` : '';
        
        html += `
            <div class="rec-card">
                <div class="rec-rank">${index + 1}</div>
                <div class="rec-name">${rec.name}</div>
                <div class="rec-price">₹${rec.price.toLocaleString('en-IN', {maximumFractionDigits: 0})}</div>
                <div class="rec-category">${rec.category || 'General'}</div>
                <div class="rec-score">Match Score: ${(rec.recommendation_score * 100).toFixed(1)}%</div>
                ${llmExplanation}
                <div class="rec-reasons">
                    ${reasonsHtml}
                </div>
            </div>
        `;
    });
    
    document.getElementById(containerId).innerHTML = html;
}

// Natural Language Search
async function executeNLSearch() {
    const query = document.getElementById('nlQueryInput').value;
    const userId = document.getElementById('userIdInput').value || null;
    
    if (!query) {
        alert('Please enter a search query');
        return;
    }
    
    try {
        // Show loading
        document.getElementById('searchResults').style.display = 'block';
        document.getElementById('queryUnderstanding').innerHTML = '<div class="loading">Understanding query</div>';
        document.getElementById('searchResultsGrid').innerHTML = '<div class="loading">Searching products</div>';
        
        const response = await fetch(`${API_BASE}/api/search`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                query: query,
                user_id: userId ? parseInt(userId) : null
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Display parsed query
            displayQueryUnderstanding(data.parsed_query);
            
            // Display results
            displayRecommendations(data.results, 'searchResultsGrid');
            
            // Show performance
            const perfTime = data.processing_time_ms.toFixed(0);
            document.getElementById('searchPerformance').innerHTML = `⚡ Searched in ${perfTime}ms`;
            document.getElementById('searchPerformance').style.background = perfTime < 2000 ? '#4caf50' : '#ff9800';
        } else {
            alert(data.error || 'Search failed');
        }
        
    } catch (error) {
        console.error('Error executing search:', error);
        alert('Error executing search');
    }
}

// Display query understanding
function displayQueryUnderstanding(parsed) {
    let html = `
        <div style="margin-bottom:10px;"><strong>🧠 AI Understanding:</strong></div>
    `;
    
    if (parsed.product_type) {
        html += `<span class="query-param">📦 Product: ${parsed.product_type}</span>`;
    }
    
    if (parsed.use_case) {
        html += `<span class="query-param">🎯 Use Case: ${parsed.use_case}</span>`;
    }
    
    if (parsed.max_budget) {
        html += `<span class="query-param">💰 Budget: ₹${parsed.max_budget.toLocaleString()}</span>`;
    }
    
    if (parsed.intent) {
        html += `<span class="query-param">🎭 Intent: ${parsed.intent}</span>`;
    }
    
    if (parsed.keywords && parsed.keywords.length > 0) {
        html += `<span class="query-param">🔑 Keywords: ${parsed.keywords.join(', ')}</span>`;
    }
    
    document.getElementById('queryUnderstanding').innerHTML = html;
}

// Cold Start
async function executeColdStart() {
    const query = document.getElementById('coldStartQuery').value;
    
    if (!query) {
        alert('Please enter a query');
        return;
    }
    
    try {
        // Show loading
        document.getElementById('coldStartResults').style.display = 'block';
        document.getElementById('suggestionsBox').innerHTML = '<div class="loading">Generating suggestions</div>';
        document.getElementById('coldStartGrid').innerHTML = '<div class="loading">Finding products</div>';
        
        const response = await fetch(`${API_BASE}/api/cold_start`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ query: query })
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Display suggestions
            displaySuggestions(data.suggestions);
            
            // Display products
            displayRecommendations(data.products, 'coldStartGrid');
        } else {
            alert(data.error || 'Cold start failed');
        }
        
    } catch (error) {
        console.error('Error executing cold start:', error);
        alert('Error executing cold start');
    }
}

// Display suggestions
function displaySuggestions(suggestions) {
    if (!suggestions || suggestions.length === 0) {
        document.getElementById('suggestionsBox').innerHTML = '<p>No suggestions available.</p>';
        return;
    }
    
    let html = '<div style="margin-bottom:10px;"><strong>To help you better, could you tell us:</strong></div>';
    
    suggestions.forEach(suggestion => {
        html += `<div class="suggestion-item">${suggestion}</div>`;
    });
    
    document.getElementById('suggestionsBox').innerHTML = html;
}

// Load trending products
async function loadTrending() {
    try {
        document.getElementById('trendingGrid').innerHTML = '<div class="loading">Loading trending products</div>';
        
        const response = await fetch(`${API_BASE}/api/trending?limit=12`);
        const data = await response.json();
        
        if (data.success) {
            displayRecommendations(data.products, 'trendingGrid');
        }
    } catch (error) {
        console.error('Error loading trending:', error);
    }
}

// Handle Enter key on inputs
document.addEventListener('DOMContentLoaded', function() {
    document.getElementById('userIdInput').addEventListener('keypress', function(e) {
        if (e.key === 'Enter') loadUserProfile();
    });
    
    document.getElementById('nlQueryInput').addEventListener('keypress', function(e) {
        if (e.key === 'Enter') executeNLSearch();
    });
    
    document.getElementById('coldStartQuery').addEventListener('keypress', function(e) {
        if (e.key === 'Enter') executeColdStart();
    });
});