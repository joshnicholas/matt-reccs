from playwright.sync_api import sync_playwright
import time

list_url = "https://www.google.com/maps/@1.4927244,-45.7579914,3z/data=!4m3!11m2!2sdFWubh68-AB2kwOxqP5IZ4aYNPV4Rg!3e3?entry=ttu&g_ep=EgoyMDI1MTAyMi4wIKXMDSoASAFQAw%3D%3D"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    print(f"Opening: {list_url}")
    page.goto(list_url, wait_until="networkidle")
    time.sleep(5)

    # Get detailed information about all elements on the page
    info = page.evaluate("""
        () => {
            const results = {
                allClasses: new Set(),
                allRoles: new Set(),
                elementsWithWarkop: [],
                linksWithText: []
            };

            // Collect all unique classes and roles
            document.querySelectorAll('*').forEach(el => {
                if (el.className && typeof el.className === 'string') {
                    el.className.split(' ').forEach(cls => {
                        if (cls) results.allClasses.add(cls);
                    });
                }
                if (el.getAttribute('role')) {
                    results.allRoles.add(el.getAttribute('role'));
                }

                // Find elements containing "Warkop"
                if (el.textContent && el.textContent.includes('Warkop')) {
                    results.elementsWithWarkop.push({
                        tag: el.tagName,
                        class: el.className,
                        role: el.getAttribute('role'),
                        ariaLabel: el.getAttribute('aria-label'),
                        textLength: el.textContent.length,
                        textPreview: el.textContent.substring(0, 100)
                    });
                }
            });

            // Find links with substantial text
            document.querySelectorAll('a').forEach(link => {
                const text = link.textContent || '';
                if (text.length > 20 && text.length < 200) {
                    results.linksWithText.push({
                        href: link.href,
                        class: link.className,
                        text: text.substring(0, 100),
                        hasRating: text.match(/\\d\\.\\d/) !== null
                    });
                }
            });

            return {
                allClasses: Array.from(results.allClasses),
                allRoles: Array.from(results.allRoles),
                elementsWithWarkop: results.elementsWithWarkop,
                linksWithText: results.linksWithText
            };
        }
    """)

    print("\n=== ALL UNIQUE CLASSES ===")
    print(info['allClasses'][:50])  # First 50 classes

    print("\n=== ALL UNIQUE ROLES ===")
    print(info['allRoles'])

    print("\n=== ELEMENTS CONTAINING 'Warkop' ===")
    for el in info['elementsWithWarkop'][:5]:
        print(f"\nTag: {el['tag']}")
        print(f"Class: {el['class']}")
        print(f"Role: {el['role']}")
        print(f"Aria-label: {el['ariaLabel']}")
        print(f"Text: {el['textPreview']}")

    print("\n=== LINKS WITH SUBSTANTIAL TEXT ===")
    for link in info['linksWithText'][:10]:
        print(f"\nHref: {link['href'][:80] if link['href'] else 'None'}")
        print(f"Has Rating: {link['hasRating']}")
        print(f"Text: {link['text']}")

    input("\nPress Enter to close...")
    browser.close()
