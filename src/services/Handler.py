import requests
from ..domains.URL import URL
import feedparser as fp

class Handler:
    @staticmethod
    def get(safe_url: URL, params: dict | None, headers: dict | None) -> requests.Response:
        try:
            return requests.get(safe_url.url, params, headers)
        except requests.ConnectionError as e:
            print(f"Error on GET method to url:{safe_url.url}.")
            raise e

    @staticmethod
    def post(safe_url: URL, headers: dict | None, payload: dict) -> requests.Response:
        try:
            return requests.post(safe_url.url, headers, json=payload)
        except requests.ConnectionError as e:
            print(f"Error on POST method to url:{safe_url.url}.")
            raise e

    @staticmethod
    def get_xml(safe_url: URL):
        try:
            xml_data = Handler.get(safe_url, headers={})
            xml_data.raise_for_status()

            feed = fp.parse(xml_data.content)

            return feed
        except:
            raise "Error on fecthing xml."