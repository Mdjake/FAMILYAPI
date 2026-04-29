import requests
import json
from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime, timedelta
from functools import wraps
import re

app = Flask(__name__)
CORS(app)  # ✅ Enable CORS for all routes

# ==================== CONFIGURATION ====================
EXTERNAL_API_URL = "https://techvishalboss.com/api/v1/lookup.php"
API_KEY = "TVB_FULL_52F4672E"  # Your fixed key
CACHE_DURATION = timedelta(hours=24)  # Cache family data for 24 hours

# Simple in-memory cache (use Redis/DB for production)
cache = {}

# ==================== HELPER FUNCTIONS ====================

def validate_aadhaar(aadhaar):
    """Basic Aadhaar validation (12 digits)"""
    return bool(re.match(r'^\d{12}$', aadhaar))

def get_cached_response(aadhaar):
    """Retrieve cached response if still valid"""
    if aadhaar in cache:
        cached_data, timestamp = cache[aadhaar]
        if datetime.now() - timestamp < CACHE_DURATION:
            return cached_data
        else:
            del cache[aadhaar]  # Remove expired cache
    return None

def fetch_from_external_api(aadhaar):
    """Fetch family data from the external API"""
    params = {
        "key": API_KEY,
        "service": "aadhar_ration",
        "aadhar": aadhaar
    }
    
    try:
        response = requests.get(EXTERNAL_API_URL, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        # Check if external API returned valid data
        if data.get("status") == "success" and data.get("data"):
            return {"success": True, **data}
        else:
            return {
                "success": False,
                "error": data.get("message", "No data found"),
                "raw_response": data
            }
            
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": f"External API request failed: {str(e)}"
        }
    except json.JSONDecodeError:
        return {
            "success": False,
            "error": "Invalid JSON response from external API"
        }

# ==================== API ENDPOINTS ====================

@app.route('/api/family', methods=['GET', 'POST', 'OPTIONS'])
def get_family_info():
    """Main endpoint to fetch family/ration card info by Aadhaar number"""
    
    # Handle preflight OPTIONS request for CORS
    if request.method == 'OPTIONS':
        return '', 200
    
    # Get Aadhaar from query param or JSON body
    if request.method == 'GET':
        aadhaar = request.args.get('aadhaar')
    else:  # POST
        data = request.get_json()
        aadhaar = data.get('aadhaar') if data else None
    
    if not aadhaar:
        return jsonify({
            "success": False,
            "error": "Missing 'aadhaar' parameter"
        }), 400
    
    # Clean and validate Aadhaar
    aadhaar = re.sub(r'\D', '', aadhaar)  # Remove non-digits
    if not validate_aadhaar(aadhaar):
        return jsonify({
            "success": False,
            "error": "Invalid Aadhaar number. Must be 12 digits."
        }), 400
    
    # Check cache first
    cached = get_cached_response(aadhaar)
    if cached:
        cached["cached"] = True
        return jsonify(cached)
    
    # Fetch from external API
    result = fetch_from_external_api(aadhaar)
    
    # Store in cache if successful
    if result.get("success"):
        cache[aadhaar] = (result, datetime.now())
    
    result["cached"] = False
    return jsonify(result)

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint for monitoring"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "cache_size": len(cache)
    })

@app.route('/api/cache/clear', methods=['POST'])
def clear_cache():
    """Clear the cache (admin use)"""
    cache.clear()
    return jsonify({"success": True, "message": "Cache cleared"})

# ==================== RUN SERVER ====================
if __name__ == '__main__':
    print("🚀 Starting Family Intelligence API Proxy...")
    print("✅ CORS enabled - frontend can call this API directly")
    print("📍 Server running on http://0.0.0.0:5000")
    print("🔗 Example: http://localhost:5000/api/family?aadhaar=123412341234")
    
    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)
