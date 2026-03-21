
#!/usr/bin/env python3
"""
Simple Web Scraper CLI Tool
Usage: python web_scraper.py [options] <url>
"""

import sys
import argparse
import requests
from lxml import html
import json
import csv
from urllib.parse import urljoin

def scrape_website(url, selector=None, output_format='text'):
    """
    Scrape a website and extract content based on CSS selector
    """
    try:
        # Send HTTP request
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        # Parse HTML
        tree = html.fromstring(response.content)
        
        if selector:
            # Extract elements based on CSS selector
            elements = tree.cssselect(selector)
            results = [elem.text_content().strip() for elem in elements if elem.text_content().strip()]
        else:
            # Extract all text
            results = [tree.text_content().strip()]
        
        # Format output
        if output_format == 'json':
            return json.dumps({"url": url, "results": results}, indent=2, ensure_ascii=False)
        elif output_format == 'csv':
            import io
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(['Index', 'Content'])
            for i, content in enumerate(results, 1):
                writer.writerow([i, content])
            return output.getvalue()
        else:
            # Plain text format
            output_lines = [f"URL: {url}", f"Found {len(results)} result(s):", "=" * 50]
            for i, content in enumerate(results, 1):
                output_lines.append(f"{i}. {content[:100]}{'...' if len(content) > 100 else ''}")
            return "\n".join(output_lines)
            
    except requests.exceptions.RequestException as e:
        return f"Error fetching URL: {e}"
    except Exception as e:
        return f"Error: {e}"

def extract_links(url):
    """
    Extract all links from a webpage
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        tree = html.fromstring(response.content)
        links = tree.xpath('//a/@href')
        
        # Convert relative URLs to absolute URLs
        absolute_links = [urljoin(url, link) for link in links if link]
        
        return absolute_links[:20]  # Return first 20 links
        
    except Exception as e:
        return [f"Error: {e}"]

def main():
    parser = argparse.ArgumentParser(description='Simple Web Scraper CLI Tool')
    parser.add_argument('url', help='URL to scrape')
    parser.add_argument('-s', '--selector', help='CSS selector for specific elements')
    parser.add_argument('-f', '--format', choices=['text', 'json', 'csv'], 
                       default='text', help='Output format (default: text)')
    parser.add_argument('-l', '--links', action='store_true', 
                       help='Extract links instead of content')
    
    args = parser.parse_args()
    
    if args.links:
        links = extract_links(args.url)
        if args.format == 'json':
            print(json.dumps({"url": args.url, "links": links}, indent=2))
        elif args.format == 'csv':
            import io
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(['Index', 'Link'])
            for i, link in enumerate(links, 1):
                writer.writerow([i, link])
            print(output.getvalue())
        else:
            print(f"Links found on {args.url}:")
            for i, link in enumerate(links, 1):
                print(f"{i}. {link}")
    else:
        result = scrape_website(args.url, args.selector, args.format)
        print(result)

if __name__ == '__main__':
    main()
