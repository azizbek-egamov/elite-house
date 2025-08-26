import requests

url = "https://notify.eskiz.uz/api/auth/login"
data = {
    "email": "umidagabullayev@gmail.com",
    "password": "dgB6h6OAK8XukMNDS3KhHkLaZZUWrvaorL3GmEQR"
}

response = requests.post(url, data=data)
token = response.json()['data']['token']
print(token)