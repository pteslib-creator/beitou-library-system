import requests
import json
import urllib3
import logging
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logger = logging.getLogger(__name__)

class WebPACApi:
    def __init__(self, school_no="423601"):
        self.school_no = school_no
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
        })
        self.session_key = ""
        self.formt = ""
        self._init_session()
        
    def _init_session(self):
        try:
            url_home = "https://eschool.tp.edu.tw/library/library.action"
            res = self.session.get(url_home, timeout=10)
            if res.status_code == 200:
                soup = BeautifulSoup(res.text, 'html.parser')
                formt = soup.find('input', {'name': 'formt'})
                session_key = soup.find('input', {'name': 'session_key'})
                if formt:
                    self.formt = formt['value']
                if session_key:
                    self.session_key = session_key['value']
        except Exception as e:
            logger.error(f"Failed to initialize session: {e}")

    def search_books(self, keyword):
        url = "https://eschool.tp.edu.tw/library/findInfo.action"
        payload = {
            'type': 'all',
            'keys': 'all',
            'orders': 'brn',
            'keyWord': keyword,
            'toschs': 'tosoff',
            'moduleNo': 'result',
            'schNo': self.school_no,
            'session_key': self.session_key,
            'formt': self.formt
        }
        try:
            res = self.session.post(url, data=payload, timeout=10)
            if res.status_code == 200:
                data = res.json()
                return data.get("dataRows", [])
            else:
                logger.error(f"Search API returned {res.status_code}: {res.text[:100]}")
        except Exception as e:
            logger.error(f"Error searching books: {e}")
        return []

    def get_holdings(self, book_id):
        url = "https://eschool.tp.edu.tw/library/findItem.action"
        payload = {
            'schNo': self.school_no,
            'bookId': str(book_id),
            'session_key': self.session_key
        }
        try:
            res = self.session.post(url, data=payload, timeout=10)
            if res.status_code == 200:
                data = res.json()
                return data.get("dataRows", [])
            else:
                logger.error(f"Holdings API returned {res.status_code}: {res.text[:100]}")
        except Exception as e:
            logger.error(f"Error fetching holdings for book {book_id}: {e}")
        return []

    def get_book_cover_url(self, brn):
        """獲取書本封面網址 (經瀏覽器驗證最穩定的格式)"""
        if not brn: return "/static/no_cover.png"
        return f"https://eschool.tp.edu.tw/library/BookPic.action?brn={brn}&schNo={self.school_no}"

    def search_and_merge(self, keyword):
        books = self.search_books(keyword)
        results = []
        for book in books:
            book_id = book.get("id")
            holdings = self.get_holdings(book_id)
            
            title = book.get("title") or book.get("title2", "")
            
            if not holdings:
                results.append({
                    "id": book_id,
                    "brn": book.get("brn", ""),
                    "title": title,
                    "author": book.get("auth", ""),
                    "publisher": book.get("pub", ""),
                    "publish_year": book.get("pbdt", ""),
                    "callNumber": book.get("sortn", ""),
                    "itemUnit": "無館藏資料",
                    "itemNo": "-",
                    "volumeNo": "-",
                    "status": "未知"
                })
                continue
                
            for holding in holdings:
                results.append({
                    "id": book_id,
                    "brn": book.get("brn", ""),
                    "title": title,
                    "author": book.get("auth", ""),
                    "publisher": book.get("pub", ""),
                    "publish_year": book.get("pbdt", ""),
                    "callNumber": holding.get("callNumber") or book.get("sortn", ""),
                    "itemUnit": holding.get("itemUnit", ""),
                    "itemNo": holding.get("itemNo", ""),
                    "volumeNo": holding.get("volumeNo", ""),
                    "status": holding.get("status", "")
                })
        return results

if __name__ == "__main__":
    api = WebPACApi()
    results = api.search_and_merge("屁屁偵探")
    print(f"Total results: {len(results)}")
    if results:
        print(json.dumps(results[:3], ensure_ascii=False, indent=2))
