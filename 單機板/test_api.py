import requests
import urllib3
import json
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

session = requests.Session()
session.verify = False
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
})

url_search = "https://eschool.tp.edu.tw/library/findinfo.action"
payload = {
    'type': 'all',
    'keys': 'all',
    'orders': 'brn',
    'keyWord': '屁屁偵探',
    'toschs': 'tosoff',
    'moduleNo': 'result',
    'schNo': '423601',
    'session_key': '',
    'formt': ''
}

res_search = session.post(url_search, data=payload)
print("Search status:", res_search.status_code)
try:
    print(json.dumps(res_search.json().get("dataRows", [])[:2], ensure_ascii=False, indent=2))
except Exception as e:
    print("Search Error:", e)
    print(res_search.text[:200])
