import requests

# Test with a real user from the database
print("Testing login endpoint with real user...")
try:
    response = requests.post("http://localhost:8000/users/login?name=Christian Ramón Lozano")
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        user = response.json()
        print(f"✅ Login successful!")
        print(f"User ID: {user['id']}")
        print(f"Name: {user['name']}")
        print(f"Credits: {user['credits']}")
        print(f"Blood Type ID: {user['blood_type_id']}")
    else:
        print(f"❌ Login failed: {response.json()}")
except Exception as e:
    print(f"❌ Error: {e}")

print("\n" + "="*50 + "\n")

# Test with non-existent user
print("Testing login endpoint with non-existent user...")
try:
    response = requests.post("http://localhost:8000/users/login?name=UsuarioQueNoExiste")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
except Exception as e:
    print(f"Error: {e}")
