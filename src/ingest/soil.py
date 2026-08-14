import requests

def main():
    # We will pretend this URL is an API for a soil sensor
    url = "https://jsonplaceholder.typicode.com/posts/1"
    print(f"Fetching soil data from {url}...")

    # Tell our 'waiter' to go get the data
    response = requests.get(url)

    # Check if the request was successful (200 means OK)
    if response.status_code == 200:
        print("Success! Here is the raw data:")
        print(response.json())
    else:
        print(f"Failed. Status code: {response.status_code}")

if __name__ == "__main__":
    main()
