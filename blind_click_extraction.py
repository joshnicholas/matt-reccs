from playwright.sync_api import sync_playwright
import csv
import time
import re

list_url = "https://www.google.com/maps/@-2.5492339,-12.7111164,3z/data=!4m3!11m2!2sdFWubh68-AB2kwOxqP5IZ4aYNPV4Rg!3e3?entry=ttu&g_ep=EgoyMDI1MTAyMi4wIKXMDSoASAFQAw%3D%3D"

places = []
seen_urls = set()

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    # Set a consistent viewport size so coordinates are predictable
    page = browser.new_page(viewport={'width': 1280, 'height': 1024})

    print(f"Opening: {list_url}")
    page.goto(list_url, wait_until="networkidle")
    time.sleep(6)

    # Take a screenshot so we can see what we're working with
    page.screenshot(path="before_clicking.png")
    print("Took screenshot: before_clicking.png")

    print("Starting blind-click extraction...")
    print("Will click at regular intervals down the left sidebar\n")

    # The left sidebar is approximately at x=200, starting at y=300
    # Place cards are roughly 100px tall
    # Let's click every 100px down the sidebar

    sidebar_x = 250  # X coordinate in the sidebar
    start_y = 350    # Starting Y coordinate (below header)
    click_interval = 95  # Pixels between clicks (place cards are ~90-100px tall)
    max_clicks = 200  # Maximum number of clicks (we'll scroll to load more)

    for i in range(max_clicks):
        click_y = start_y + (i * click_interval)

        try:
            print(f"[{i+1}/{max_clicks}] Clicking at ({sidebar_x}, {click_y})...")

            # Store current URL
            before_url = page.url

            # Click at the coordinates
            page.mouse.click(sidebar_x, click_y)
            time.sleep(2)  # Wait for page to update

            # Check if URL changed
            after_url = page.url

            if after_url != before_url and '/place/' in after_url:
                if after_url not in seen_urls:
                    seen_urls.add(after_url)
                    print(f"  ✓ Found new place!")

                    # Extract data from the popup/detail panel
                    place_name = "Unknown"
                    rating = "N/A"
                    reviews = "N/A"
                    address = "N/A"

                    try:
                        # Wait for the detail popup to fully load
                        time.sleep(1.5)

                        # Get the place name from h1
                        try:
                            h1_elem = page.locator('h1').first
                            if h1_elem.count() > 0:
                                place_name = h1_elem.inner_text().strip()
                        except:
                            pass

                        # Get all text from the detail panel
                        try:
                            panel_text = page.inner_text('[role="main"]')

                            # Rating: look for pattern like "4.8"
                            rating_match = re.search(r'(\d+\.\d+)', panel_text)
                            if rating_match:
                                rating = rating_match.group(1)

                            # Reviews: look for pattern like "(242)"
                            review_match = re.search(r'\((\d+[,\d]+)\)', panel_text)
                            if review_match:
                                reviews = review_match.group(1).replace(',', '')

                            # Address: look for text that appears to be an address
                            # Split by lines and find address-like content
                            lines = panel_text.split('\n')
                            for line in lines:
                                line = line.strip()
                                # Address typically has numbers and is 15-150 chars
                                if 15 < len(line) < 150 and any(char.isdigit() for char in line):
                                    # Check for address indicators
                                    if (',' in line or
                                        'street' in line.lower() or 'st' in line.lower() or
                                        'road' in line.lower() or 'rd' in line.lower() or
                                        'avenue' in line.lower() or 'ave' in line.lower() or
                                        'drive' in line.lower() or 'lane' in line.lower()):
                                        address = line
                                        break
                        except:
                            pass

                        place_data = {
                            'name': place_name,
                            'rating': rating,
                            'reviews': reviews,
                            'address': address,
                            'url': after_url
                        }

                        places.append(place_data)
                        print(f"  Name: {place_name}")
                        print(f"  Rating: {rating} ({reviews} reviews)")
                        print(f"  Address: {address[:60]}..." if len(address) > 60 else f"  Address: {address}")

                    except Exception as e:
                        print(f"  Error extracting data: {e}")

                    # Go back to list
                    page.go_back()
                    time.sleep(1.5)

                else:
                    print(f"  Already seen this place")
                    # Go back
                    page.go_back()
                    time.sleep(1)

            elif after_url != before_url:
                print(f"  URL changed but not a place: {after_url[:50]}...")
                # Go back
                page.go_back()
                time.sleep(1)
            else:
                print(f"  No URL change - might have clicked UI element")

        except Exception as e:
            print(f"  Error: {e}")
            # Check if browser is still open
            try:
                page.url  # This will fail if page is closed
                page.go_back()
                time.sleep(1)
            except:
                print("  Browser may have closed - stopping")
                break

        # Every 6 clicks, scroll down the sidebar to load more items
        if (i + 1) % 6 == 0:
            print("\n  Scrolling sidebar to load more items...")
            try:
                page.evaluate("""
                    () => {
                        const sidebar = document.querySelector('[role="main"]');
                        if (sidebar) {
                            sidebar.scrollBy(0, 500);
                        }
                    }
                """)
                time.sleep(1)
            except:
                pass
            print()

    browser.close()

# Save results
if places:
    with open('places.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['name', 'rating', 'reviews', 'address', 'url'])
        writer.writeheader()
        writer.writerows(places)

    print(f"\n✓✓✓ SUCCESS! ✓✓✓")
    print(f"✓ Extracted {len(places)} unique places!")
    print(f"✓ Saved to places.csv")

    # Show first few
    print("\nFirst 10 results:")
    for j, place in enumerate(places[:10], 1):
        print(f"  {j}. {place['name']}")
        print(f"      {place['rating']} ★ ({place['reviews']} reviews)")
        print(f"      {place['address']}")
else:
    print("\n✗ No places extracted")
    print("Try adjusting the sidebar_x or start_y coordinates to match your screen")
