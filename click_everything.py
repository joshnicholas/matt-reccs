from playwright.sync_api import sync_playwright
import csv
import time
import re

list_url = "https://www.google.com/maps/data=!4m3!11m2!2sdFWubh68-AB2kwOxqP5IZ4aYNPV4Rg!3e3?entry=ttu&g_ep=EgoyMDI1MTAyMi4wIKXMDSoASAFQAw%3D%3D"

places = []
seen_urls = set()

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    print(f"Opening: {list_url}")
    page.goto(list_url, wait_until="networkidle")
    time.sleep(5)

    # Scroll the sidebar to load all items
    print("Scrolling sidebar to load all items...")
    for _ in range(20):  # Scroll 20 times
        page.evaluate("""
            () => {
                const sidebar = document.querySelector('[role="main"]');
                if (sidebar) {
                    sidebar.scrollBy(0, 500);
                }
            }
        """)
        time.sleep(0.5)

    print("Finding all clickable elements in sidebar...")

    # Get all divs in the sidebar that might be place cards
    # They're typically in the main panel
    clickable_elements = page.evaluate("""
        () => {
            const elements = [];
            const sidebar = document.querySelector('[role="main"]');

            if (!sidebar) return elements;

            // Find all divs that have significant content
            const allDivs = sidebar.querySelectorAll('div');
            const seen = new Set();

            allDivs.forEach((div, index) => {
                // Check if this div looks like a place card:
                // - Has some text
                // - Not too deeply nested
                // - Hasn't been seen before
                const text = div.textContent || '';
                const rect = div.getBoundingClientRect();

                // Must have text, be visible, and be in a reasonable size range
                if (text.length > 20 && text.length < 500 &&
                    rect.width > 100 && rect.height > 50 && rect.height < 300) {

                    // Check if it contains rating-like content
                    const hasRating = text.match(/\\d\\.\\d/) !== null;
                    const hasReviewCount = text.match(/\\(\\d+\\)/) !== null;

                    if (hasRating || hasReviewCount) {
                        const key = text.substring(0, 50);
                        if (!seen.has(key)) {
                            seen.add(key);
                            elements.push({
                                index: index,
                                text: text.substring(0, 200),
                                hasRating: hasRating,
                                top: rect.top,
                                left: rect.left
                            });
                        }
                    }
                }
            });

            return elements;
        }
    """)

    print(f"Found {len(clickable_elements)} potential place cards")

    # Now click on each one by its position
    for i, elem_info in enumerate(clickable_elements[:50], 1):  # Limit to first 50
        try:
            print(f"\n[{i}/{min(50, len(clickable_elements))}] Clicking element...")

            # Click at the position
            page.mouse.click(elem_info['left'] + 50, elem_info['top'] + 50)
            time.sleep(1.5)

            # Check if URL changed to a place URL
            current_url = page.url

            if '/place/' in current_url and current_url not in seen_urls:
                seen_urls.add(current_url)

                # Extract place name from URL or page
                place_name = "Unknown"

                # Try to get name from the heading in the detail panel
                try:
                    name_elem = page.locator('h1').first
                    if name_elem.count() > 0:
                        place_name = name_elem.inner_text()
                except:
                    # Fallback: extract from URL
                    name_match = re.search(r'/place/([^/]+)', current_url)
                    if name_match:
                        place_name = name_match.group(1).replace('+', ' ')

                # Extract rating from page
                rating = "N/A"
                reviews = "N/A"

                try:
                    # Look for rating in the detail panel
                    page_text = page.locator('[role="main"]').inner_text()
                    rating_match = re.search(r'(\d+\.\d+)', page_text)
                    review_match = re.search(r'\((\d+[,\d]+)\s*reviews?\)', page_text, re.IGNORECASE)

                    if rating_match:
                        rating = rating_match.group(1)
                    if review_match:
                        reviews = review_match.group(1).replace(',', '')
                except:
                    pass

                place_data = {
                    'name': place_name,
                    'rating': rating,
                    'reviews': reviews,
                    'url': current_url
                }

                places.append(place_data)
                print(f"  ✓ Found: {place_name} ({rating})")
                print(f"  URL: {current_url[:80]}...")

            else:
                print(f"  ✗ Not a place URL or already seen")

            # Go back to the list view
            page.go_back()
            time.sleep(1)

        except Exception as e:
            print(f"  ✗ Error: {e}")
            # Try to recover by going back
            try:
                page.go_back()
                time.sleep(1)
            except:
                pass

    browser.close()

# Save results
if places:
    with open('places.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['name', 'rating', 'reviews', 'url'])
        writer.writeheader()
        writer.writerows(places)

    print(f"\n✓ Extracted {len(places)} places!")
    print(f"✓ Saved to places.csv")

    # Show first few
    print("\nFirst few results:")
    for place in places[:5]:
        print(f"  - {place['name']} ({place['rating']} ★, {place['reviews']} reviews)")
else:
    print("\n✗ No places extracted")
