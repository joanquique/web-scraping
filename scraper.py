import csv
import json
import time
import random
from dataclasses import dataclass, asdict
from typing import List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


BASE = "https://books.toscrape.com/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
}


@dataclass
class Product:
    title: str
    price: str
    availability: str
    rating: Optional[str]
    upc: Optional[str]
    category: Optional[str]
    url: str


def get_soup(url: str, session: requests.Session) -> BeautifulSoup:
    r = session.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")


def extract_listing_links(listing_url: str, session: requests.Session, limit: int = 20) -> List[str]:
    soup = get_soup(listing_url, session)

    links = []
    for a in soup.select("article.product_pod h3 a"):
        href = a.get("href")
        if not href:
            continue
        links.append(urljoin(listing_url, href))

        if len(links) >= limit:
            break

    # dedupe
    seen = set()
    uniq = []
    for u in links:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return uniq


def extract_product_detail(url: str, session: requests.Session) -> Product:
    soup = get_soup(url, session)

    title = soup.select_one("div.product_main h1").get_text(strip=True)
    price = soup.select_one("p.price_color").get_text(strip=True)
    availability = soup.select_one("p.instock.availability").get_text(" ", strip=True)

    rating = None
    rating_el = soup.select_one("p.star-rating")
    if rating_el:
        # clases: star-rating Three / Four / Five etc.
        classes = rating_el.get("class", [])
        rating = next((c for c in classes if c != "star-rating"), None)

    # tabla de info (UPC, etc.)
    upc = None
    for row in soup.select("table.table.table-striped tr"):
        th = row.select_one("th")
        td = row.select_one("td")
        if th and td and th.get_text(strip=True) == "UPC":
            upc = td.get_text(strip=True)
            break

    category = None
    crumbs = soup.select("ul.breadcrumb li a")
    if crumbs and len(crumbs) >= 3:
        category = crumbs[2].get_text(strip=True)

    return Product(
        title=title,
        price=price,
        availability=availability,
        rating=rating,
        upc=upc,
        category=category,
        url=url
    )


def save_csv(products: List[Product], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["title", "price", "availability", "rating", "upc", "category", "url"]
        )
        writer.writeheader()
        for p in products:
            writer.writerow(asdict(p))


def save_json(products: List[Product], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(p) for p in products], f, ensure_ascii=False, indent=2)


def main():
    listing_url = urljoin(BASE, "catalogue/category/books_1/index.html")

    with requests.Session() as session:
        print(f"Listado: {listing_url}")
        links = extract_listing_links(listing_url, session, limit=20)
        print(f"Links encontrados: {len(links)}")

        products: List[Product] = []
        for i, link in enumerate(links, start=1):
            print(f"[{i}/{len(links)}] {link}")
            products.append(extract_product_detail(link, session))
            time.sleep(random.uniform(0.6, 1.2))

        save_csv(products, "products.csv")
        save_json(products, "products.json")
        print("Listo ✅ Guardado: products.csv y products.json")


if __name__ == "__main__":
    main()