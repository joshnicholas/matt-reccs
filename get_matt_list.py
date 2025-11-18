
from playwright.sync_api import sync_playwright
import csv
import time
import re


def extract_google_maps_list(list_url: str, output_file: str = "places.csv"):
    """
    Extract all places from a Google Maps list URL.

    Args:
        list_url: The URL of your Google Maps list (e.g., https://maps.google.com/maps/list/...)
        output_file: Where to save the results (default: places.csv)

    Returns:
        List of dictionaries containing place data
    """

    places = []

    with sync_playwright() as p:
        # Launch browser
        browser = p.chromium.launch(headless=False)  # Set to True to hide browser
        page = browser.new_page()

        print(f"Opening list: {list_url}")
        page.goto(list_url, wait_until="networkidle")

        # Wait for the page to load
        time.sleep(3)

        # Wait for list items to appear - these are the place cards
        # Look for a common pattern in Maps lists
        try:
            print("Waiting for place cards to load...")
            page.wait_for_selector('a[href*="/place/"], div[role="article"], [aria-label*="★"]', timeout=10000)
            print("Place cards loaded!")
        except:
            print("Timeout waiting for place cards - continuing anyway")

        # Give it a bit more time to fully render
        time.sleep(3)

        # Find all place cards in the list
        print("Extracting places...")

        # Try multiple selectors for the scrollable container
        scrollable = None
        selectors_to_try = [
            '[role="feed"]',
            'div[role="main"]',
            '.m6QErb',  # Google Maps sidebar
            '[aria-label*="Results"]',
            'div[style*="overflow"]'
        ]

        for selector in selectors_to_try:
            try:
                element = page.locator(selector).first
                if element.count() > 0:
                    scrollable = element
                    print(f"Found scrollable container with selector: {selector}")
                    break
            except:
                continue

        # Scroll through the list to load all items
        if scrollable:
            print("Scrolling to load all items...")
            last_height = 0
            scroll_attempts = 0
            max_scrolls = 50  # Prevent infinite loops

            while scroll_attempts < max_scrolls:
                try:
                    # Scroll down
                    scrollable.evaluate("el => el.scrollTo(0, el.scrollHeight)")
                    time.sleep(2)

                    # Check if we've reached the bottom
                    new_height = scrollable.evaluate("el => el.scrollHeight")
                    if new_height == last_height:
                        break
                    last_height = new_height
                    scroll_attempts += 1
                except Exception as e:
                    print(f"Scroll error: {e}")
                    break

            print(f"Completed {scroll_attempts} scrolls")
        else:
            print("Warning: Could not find scrollable container. Will try to extract visible places.")
        
        # Wait for content to load and check if we're on a list page
        time.sleep(5)

        # Check page title to verify it's a list
        page_title = page.title()
        print(f"Page title: {page_title}")

        # Look for the specific list container
        print("Looking for place cards...")

        # Save current DOM for debugging
        page.evaluate("() => window.scrollTo(0, 200)")
        time.sleep(2)

        # New Strategy: Find clickable elements containing place names
        # Google Maps uses <a> tags for place cards
        place_elements = []
        try:
            # JavaScript to find all links that look like place cards
            result = page.evaluate("""
                () => {
                    //  Find all <a> tags
                    const allLinks = Array.from(document.querySelectorAll('a'));
                    const places = [];

                    allLinks.forEach((link, index) => {
                        const text = link.textContent || '';
                        const href = link.href || '';
                        const ariaLabel = link.getAttribute('aria-label') || '';

                        // Place cards typically have:
                        // 1. Substantial text content (name + details)
                        // 2. May have href or be clickable
                        // 3. Text length between 20-300 chars
                        if (text.length > 15 && text.length < 400) {
                            // Try to determine if this looks like a place
                            const hasRating = text.match(/\\d\\.\\d/) !== null;  // e.g., "4.8"
                            const hasReviewCount = text.match(/\\(\\d+\\)/) !== null;  // e.g., "(242)"
                            const hasPrice = text.includes('$') || text.includes('¥') || text.includes('HKD');

                            if (hasRating || hasReviewCount || ariaLabel.length > 10) {
                                const firstLine = text.split('\\n')[0] || text.substring(0, 50);
                                places.push({
                                    index: index,
                                    href: href,
                                    ariaLabel: ariaLabel,
                                    text: text.substring(0, 200),
                                    firstLine: firstLine,
                                    hasRating: hasRating,
                                    hasReviewCount: hasReviewCount
                                });
                            }
                        }
                    });

                    return places;
                }
            """)

            print(f"\nFound {len(result)} potential place links")
            for item in result[:8]:
                print(f"  - {item.get('firstLine', '')[:60]}")

            # Now locate these elements
            for item in result:
                try:
                    # Use nth selector to get the exact link
                    elem = page.locator('a').nth(item['index'])
                    if elem.count() > 0:
                        place_elements.append((elem, item))
                except Exception as e:
                    print(f"Error locating element {item['index']}: {e}")
                    continue

            print(f"Successfully located {len(place_elements)} clickable elements")

        except Exception as e:
            print(f"Error finding place cards: {e}")

        # If still no elements, save debug info
        if not place_elements:
            print("\nNo places found. Saving debug files...")
            page.screenshot(path="debug_screenshot.png")

            # Save the rendered HTML
            with open("debug_page_rendered.html", "w", encoding="utf-8") as f:
                f.write(page.content())

            print("\nDebugging files saved:")
            print("  - debug_screenshot.png (visual)")
            print("  - debug_page_rendered.html (HTML after JS execution)")
            print("\nPlease verify:")
            print("  1. The URL is for a Google Maps LIST (should have 'list' in the URL)")
            print("  2. You're signed into the Google account that owns the list")
            print("  3. The list is not empty")

            browser.close()
            return places

        print(f"\nExtracting data from {len(place_elements)} places...")

        for i, (element, item_data) in enumerate(place_elements, 1):
            try:
                # Click on the element to activate it and get the URL
                try:
                    element.click()
                    time.sleep(1.2)  # Wait for the page to update

                    # Get the current URL which should now include the place
                    current_url = page.url
                    place_url = current_url if '/place/' in current_url else "N/A"

                except Exception as e:
                    print(f"  Could not click element {i}: {e}")
                    place_url = item_data.get('href', 'N/A')

                # Extract name from firstLine or ariaLabel
                name = item_data.get('firstLine', '').strip()
                if not name or len(name) < 2:
                    name = item_data.get('ariaLabel', '').strip()
                if not name or len(name) < 2:
                    # Try from full text
                    text_lines = item_data.get('text', '').split('\n')
                    name = text_lines[0].strip() if text_lines else "N/A"

                # Try to extract rating and reviews from text content
                rating = "N/A"
                reviews = "N/A"

                text_content = item_data.get('text', '')
                # Look for patterns like "4.8" and "(242)"
                rating_match = re.search(r'(\d+\.\d+)', text_content)
                review_match = re.search(r'\((\d+[,\d]*)\)', text_content)

                if rating_match:
                    rating = rating_match.group(1)
                if review_match:
                    reviews = review_match.group(1).replace(',', '')

                place_data = {
                    'name': name,
                    'rating': rating,
                    'reviews': reviews,
                    'url': place_url
                }

                places.append(place_data)
                print(f"  {i}. {name} ({rating})")

            except Exception as e:
                print(f"  Error extracting place {i}: {e}")
                continue
        
        browser.close()
    
    # Save to CSV file
    if places:
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['name', 'rating', 'reviews', 'url'])
            writer.writeheader()
            writer.writerows(places)
    
    print(f"\n✓ Extracted {len(places)} places")
    print(f"✓ Saved to {output_file}")
    
    return places


# Example usage
if __name__ == "__main__":
    # Replace with your Google Maps list URL
    list_url = "https://www.google.com/maps/@-2.5492339,-12.7111164,3z/data=!4m3!11m2!2sdFWubh68-AB2kwOxqP5IZ4aYNPV4Rg!3e3?entry=ttu&g_ep=EgoyMDI1MTAyMi4wIKXMDSoASAFQAw%3D%3D"
    
    places = extract_google_maps_list(list_url)
    
    # Print first few results
    print("\nSample results:")
    for place in places[:3]:
        print(f"\nName: {place['name']}")
        print(f"Rating: {place['rating']} ({place['reviews']} reviews)")
        print(f"URL: {place['url']}")