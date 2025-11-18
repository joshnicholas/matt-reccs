from playwright.sync_api import sync_playwright
import time
import csv
import re

list_url = "https://www.google.com/maps/@1.4927244,-45.7579914,3z/data=!4m3!11m2!2sdFWubh68-AB2kwOxqP5IZ4aYNPV4Rg!3e3?entry=ttu&g_ep=EgoyMDI1MTAyMi4wIKXMDSoASAFQAw%3D%3D"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    print(f"Opening: {list_url}")
    page.goto(list_url, wait_until="networkidle")
    time.sleep(5)

    # Find the list container
    places_data = page.evaluate("""
        () => {
            const places = [];

            // Find elements with role="list"
            const listElements = Array.from(document.querySelectorAll('[role="list"]'));

            console.log('Found', listElements.length, 'list elements');

            listElements.forEach(list => {
                // Get all children of the list
                const children = Array.from(list.children);

                children.forEach((child, index) => {
                    const text = child.textContent || '';

                    // Look for elements that have place-like content
                    if (text.length > 20) {
                        places.push({
                            index: index,
                            text: text,
                            className: child.className,
                            hasRating: text.match(/\\d\\.\\d/) !== null,
                            preview: text.substring(0, 150)
                        });
                    }
                });
            });

            return places;
        }
    """)

    print(f"\nFound {len(places_data)} potential places from list elements")

    for place in places_data[:10]:
        print(f"\n{place['index']}: {place['preview']}")
        print(f"  Has rating: {place['hasRating']}")

    # Try to click on each one
    print("\n\nAttempting to extract data by clicking...")
    results = []

    for i, place_info in enumerate(places_data[:10], 1):  # Try first 10
        try:
            # Find the element by its class and text
            selector = f'[role="list"] > .{place_info["className"].split()[0]}'
            elements = page.locator(selector).all()

            if place_info['index'] < len(elements):
                elem = elements[place_info['index']]
                print(f"\nClicking on place {i}...")

                elem.click()
                time.sleep(1.5)

                # Get URL
                current_url = page.url
                place_url = current_url if '/place/' in current_url else "N/A"

                # Extract name and rating from text
                text = place_info['text']
                lines = [l.strip() for l in text.split('\n') if l.strip()]
                name = lines[0] if lines else "N/A"

                rating_match = re.search(r'(\d+\.\d+)', text)
                review_match = re.search(r'\((\d+[,\d]*)\)', text)

                results.append({
                    'name': name,
                    'rating': rating_match.group(1) if rating_match else "N/A",
                    'reviews': review_match.group(1).replace(',', '') if review_match else "N/A",
                    'url': place_url
                })

                print(f"  ✓ {name}")

        except Exception as e:
            print(f"  ✗ Error: {e}")

    # Save to CSV
    if results:
        with open('places_extracted.csv', 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['name', 'rating', 'reviews', 'url'])
            writer.writeheader()
            writer.writerows(results)

        print(f"\n✓ Saved {len(results)} places to places_extracted.csv")

    input("\nPress Enter to close...")
    browser.close()
