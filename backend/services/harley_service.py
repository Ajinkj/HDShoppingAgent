import asyncio
import urllib.parse
from typing import List, Dict, Any
from core.browser import BrowserManager

async def search_products(query: str, facets: Dict[str, str] = None) -> Dict[str, Any]:
    print(f"Executing search for query: {query} with facets={facets}")
    browser = BrowserManager.get_browser()
    if not browser:
        print("Browser not initialized.")
        return []
    
    context = await browser.new_context()
    encoded_query = urllib.parse.quote(query)
    facet_str = ""
    if facets:
        for idx, (key, val) in enumerate(facets.items(), start=1):
            facet_str += f";x{idx}={urllib.parse.quote(key)};q{idx}={urllib.parse.quote(val)}"
            
    # We navigate to the short search URL and intercept the hidden Bloomreach network call
    search_page_url = f"https://www.harley-davidson.com/us/en/search.html?format=json;i=1;locale=en-US;q={encoded_query};sp_cs=UTF-8{facet_str}"
    print(f"Navigating to {search_page_url} to intercept search payload...")
    
    extracted_data = {
        "products": [],
        "facets": {}
    }
    response_event = asyncio.Event()
    
    async def handle_response(response):
        if "www.harley-davidson.com/br/search/" in response.url and "request_type=search" in response.url and "domain_key=harley_davidson_en_products_online" in response.url and response.request.resource_type in ["fetch", "xhr"]:
            if response_event.is_set():
                return
            try:
                body = await response.json()
                docs = body.get("response", {}).get("docs", [])
                
                print(f"Intercepted definitive Bloomreach API successfully. Found {len(docs)} documents.")
                
                # Grab facet counts regardless of if docs is empty, so we know what's available
                extracted_data["facets"] = body.get("facet_counts", {}).get("facet_fields", {})
                
                for doc in docs:
                    base_code = doc.get("baseProductCode", "")
                    title = doc.get("title", doc.get("formattedName", ""))
                    
                    if not base_code or not title:
                        continue
                        
                    item = {
                        "baseProductCode": base_code,
                        "pid": doc.get("pid", ""),
                        "title": title,
                        "priceFormatted": doc.get("priceFormatted", ""),
                        "primaryThumbnailUrl": doc.get("defaultProductThumbnailUrl", doc.get("primaryThumbnailUrl", doc.get("thumb_image", "")))
                    }
                    extracted_data["products"].append(item)
                        
                response_event.set()
            except Exception as e:
                pass # ignore JSON errors from pre-flight or failed requests

    try:
        page = await context.new_page()
        page.on("response", handle_response)
        
        # We wait until domcontentloaded to handle the event listener, but sometimes the page loads faster
        asyncio.create_task(page.goto(search_page_url, wait_until="domcontentloaded"))
        
        # Wait for our interceptor to grab the data, timeout safely
        try:
            await asyncio.wait_for(response_event.wait(), timeout=12.0)
            print(f"Extraction complete. Found: {len(extracted_data['products'])} items.")
        except asyncio.TimeoutError:
            print("Timeout waiting for Bloomreach intercept with populated documents...")
    except Exception as e:
        print(f"Error during navigation and interception: {e}")
    finally:
        await context.close()
        
    return extracted_data

async def get_product_details(base_product_code: str) -> Dict[str, Any]:
    print(f"Executing product details fetch for: {base_product_code}")
    browser = BrowserManager.get_browser()
    if not browser:
        return {}
    
    context = await browser.new_context()
    api_url = f"https://www.harley-davidson.com/us/en/api-commerce/s/products/{base_product_code}/product-price-lite"
    
    try:
        page = await context.new_page()
        response = await page.request.get(api_url)
        print(f"Product API Status for {base_product_code}: {response.status}")
        if response.ok:
            data = await response.json()
            print(f"Product Details API successful.")
            return data
        else:
            error_data = await response.text()
            print(f"Product API failed with status {response.status}. Body: {error_data}")
    except Exception as e:
        print(f"Error extracting product details: {e}")
    finally:
        await context.close()
        
    return {}
