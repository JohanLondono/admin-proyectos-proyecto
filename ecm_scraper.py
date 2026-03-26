import argparse
import re
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
    Error as PlaywrightError,
)


BASE_URL = "https://ecm.uniquindio.edu.co/busavanzada.php?"
TARGET_TERMS = ["academico", "superior"]


def normalize_text(value: str) -> str:
    value = value.strip().lower()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return value


def safe_filename(name: str) -> str:
    name = re.sub(r"[^\w\-. ]+", "_", name.strip(), flags=re.UNICODE)
    return re.sub(r"\s+", "_", name).strip("_") or "archivo.pdf"


def find_tipo_select(page):
    selectors = [
        'select[name*="tipo" i]',
        'select[id*="tipo" i]',
        'form select',
    ]
    for s in selectors:
        loc = page.locator(s)
        if loc.count() > 0:
            return loc.first
    raise RuntimeError("No se encontró el selector de tipo de documento.")


def extract_options(tipo_select):
    # Devuelve lista de dicts: [{"value": "...", "text": "..."}]
    return tipo_select.evaluate(
        """(sel) => Array.from(sel.options)
            .map(o => ({ value: o.value, text: (o.textContent || '').trim() }))
            .filter(o => o.value && o.text)"""
    )


def group_options_by_term(options):
    grouped = {term: [] for term in TARGET_TERMS}
    for opt in options:
        text_n = normalize_text(opt["text"])
        for term in TARGET_TERMS:
            if term in text_n:
                grouped[term].append(opt)
    return grouped


def filter_target_options(options):
    filtered = []
    seen_values = set()
    for opt in options:
        text_n = normalize_text(opt["text"])
        if not any(term in text_n for term in TARGET_TERMS):
            continue
        value = opt.get("value")
        if not value or value in seen_values:
            continue
        seen_values.add(value)
        filtered.append(opt)
    return filtered


def open_search_page(context):
    page = context.new_page()
    page.goto(BASE_URL, wait_until="domcontentloaded")
    tipo_select = find_tipo_select(page)
    return page, tipo_select


def click_buscar(page, tipo_select):
    # El sitio tiene más de un botón "Buscar"; debemos usar el del formulario
    # avanzado que contiene el selector "tipo".
    form = tipo_select.locator("xpath=ancestor::form[1]")
    candidates = [
        '#main-query-submit',
        'input[type="submit"][value*="Buscar" i]',
        'button[type="submit"]',
        'button:has-text("Buscar")',
    ]
    for s in candidates:
        loc = form.locator(s)
        if loc.count() > 0:
            loc.first.click()
            page.wait_for_load_state("domcontentloaded")
            return
    raise RuntimeError("No se encontró el botón Buscar del formulario avanzado.")


def result_links_on_page(page):
    # Heurística: links visibles dentro de tablas/listados, no PDF directo
    links = page.evaluate(
        """() => {
            const anchors = Array.from(document.querySelectorAll('a[href]'));
            const out = [];
            for (const a of anchors) {
                const text = (a.textContent || '').trim();
                const href = a.getAttribute('href') || '';
                const abs = a.href || href;
                if (!text || text.length < 4) continue;
                if (/\\.pdf(\\?|$)/i.test(href) || /\\.pdf(\\?|$)/i.test(abs)) continue;
                if (/javascript:void/i.test(href)) continue;
                // Evita menús obvios
                if (/buscar|inicio|siguiente|anterior|salir|ayuda/i.test(text)) continue;
                out.push({ text, href: abs });
            }
            // Deduplicar por href+text
            const seen = new Set();
            return out.filter(x => {
                const k = x.text + '|' + x.href;
                if (seen.has(k)) return false;
                seen.add(k);
                return true;
            });
        }"""
    )
    return links


def find_download_link(page):
    candidates = [
        'a[href$=".pdf" i]',
        'a[href*=".pdf?" i]',
        'a:has-text(".pdf")',
        'a:has-text("Descargar")',
    ]
    for s in candidates:
        loc = page.locator(s)
        if loc.count() > 0:
            return loc.first
    return None


def extract_pdf_url_candidates(page):
    return page.evaluate(
        """() => {
            const urls = new Set();
            const pushUrl = (u) => {
                if (!u) return;
                try {
                    urls.add(new URL(u, window.location.href).href);
                } catch (_) {
                    // Ignorar URLs mal formadas.
                }
            };

            pushUrl(window.location.href);

            for (const a of document.querySelectorAll('a[href]')) {
                const href = a.getAttribute('href') || '';
                const text = (a.textContent || '').trim().toLowerCase();
                if (/\.pdf(\?|$)/i.test(href) || /descargar|download|archivo|fichero/i.test(text)) {
                    pushUrl(href);
                }
            }

            for (const el of document.querySelectorAll('iframe[src], embed[src], object[data], source[src]')) {
                pushUrl(el.getAttribute('src') || el.getAttribute('data'));
            }

            return Array.from(urls);
        }"""
    )


def response_looks_like_pdf(response):
    ctype = (response.headers.get("content-type") or "").lower()
    if "application/pdf" in ctype:
        return True
    body = response.body()
    return body.startswith(b"%PDF")


def save_pdf_from_detail(page, out_dir: Path, fallback_name: str) -> bool:
    dl = find_download_link(page)
    href = dl.get_attribute("href") if dl else ""
    title_text = dl.inner_text().strip() if dl and dl.count() > 0 else ""
    filename_hint = title_text or fallback_name or "archivo"
    if not filename_hint.lower().endswith(".pdf"):
        filename_hint += ".pdf"
    filename_hint = safe_filename(filename_hint)

    # Intento 1: descarga directa por URLs candidatas (incluye visor PDF).
    candidates = []
    if href:
        candidates.append(urljoin(page.url, href))
    candidates.extend(extract_pdf_url_candidates(page))

    dedup_candidates = []
    seen = set()
    for url in candidates:
        if not url or url in seen:
            continue
        seen.add(url)
        dedup_candidates.append(url)

    for candidate_url in dedup_candidates:
        try:
            resp = page.context.request.get(candidate_url, timeout=15000)
            if not resp.ok:
                continue
            if not response_looks_like_pdf(resp):
                continue
            out_path = out_dir / filename_hint
            out_path.write_bytes(resp.body())
            return True
        except Exception:
            continue

    # Intento 2: evento de descarga al hacer click
    if dl:
        try:
            with page.expect_download(timeout=10000) as dlinfo:
                dl.click()
            download = dlinfo.value
            suggested = download.suggested_filename or filename_hint
            out_path = out_dir / safe_filename(suggested)
            download.save_as(str(out_path))
            return True
        except PlaywrightTimeoutError:
            # Algunos enlaces llevan a visor en la misma pestaña sin download.
            pass
        except Exception:
            pass

    return False


def go_next_results_page(page) -> bool:
    if page.is_closed():
        return False

    candidates = [
        'a:has-text("Siguiente")',
        'a:has-text(">>")',
        'a[rel="next"]',
    ]
    try:
        for s in candidates:
            loc = page.locator(s)
            if loc.count() > 0:
                loc.first.click()
                page.wait_for_load_state("networkidle")
                return True
    except PlaywrightError:
        return False

    return False


def scrape_for_term(context, term, options, limit, base_output: Path):
    term_dir = base_output / term
    term_dir.mkdir(parents=True, exist_ok=True)

    downloaded_total = 0
    visited_detail_urls = set()

    for opt in options:
        downloaded_option = 0
        option_label = opt.get("text", "Opcion sin nombre")
        print(f"[{term}] Entrando a opción: {option_label}")

        page = None
        try:
            page, tipo_select = open_search_page(context)
            tipo_select.select_option(opt["value"])
            click_buscar(page, tipo_select)
        except Exception:
            if page and not page.is_closed():
                page.close()
            continue

        page_guard = 0
        while downloaded_option < limit and page_guard < 20:
            page_guard += 1
            try:
                results = result_links_on_page(page)
            except Exception:
                break

            for item in results:
                if downloaded_option >= limit:
                    break

                detail_url = item["href"]
                if not detail_url or detail_url in visited_detail_urls:
                    continue
                visited_detail_urls.add(detail_url)

                detail_page = None
                try:
                    detail_page = context.new_page()
                    detail_page.goto(detail_url, wait_until="domcontentloaded", timeout=15000)
                    ok = save_pdf_from_detail(
                        page=detail_page,
                        out_dir=term_dir,
                        fallback_name=item["text"],
                    )
                    if ok:
                        downloaded_option += 1
                        downloaded_total += 1
                        print(f"[{term}] {downloaded_option}/{limit} en opción -> {item['text']}")
                except Exception:
                    pass
                finally:
                    if detail_page and not detail_page.is_closed():
                        detail_page.close()

            if downloaded_option >= limit:
                break

            if not go_next_results_page(page):
                break

        if page and not page.is_closed():
            page.close()

        print(f"[{term}] Descargados en opción '{option_label}': {downloaded_option}")

    print(f"[{term}] Descargados totales: {downloaded_total}")
    return downloaded_total


def main():
    parser = argparse.ArgumentParser(description="Scraper ECM Uniquindío")
    parser.add_argument("--limit", type=int, default=15, help="Máximo por opción")
    parser.add_argument(
        "--output",
        type=str,
        default="./admin-proyectos-proyecto/downloads",
        help="Directorio de salida",
    )
    parser.add_argument("--headless", action="store_true", help="Ejecutar sin UI")
    args = parser.parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        context = browser.new_context(accept_downloads=True)
        page, tipo_select = open_search_page(context)
        options = extract_options(tipo_select)
        page.close()
        grouped = group_options_by_term(options)
        filtered_options = filter_target_options(options)

        print(f"Opciones totales con términos objetivo: {len(filtered_options)}")
        for opt in filtered_options:
            print(f"- {opt['text']}")

        for term in TARGET_TERMS:
            if not grouped[term]:
                print(f"[{term}] Sin opciones detectadas.")
                continue
            print(f"[{term}] Opciones detectadas: {len(grouped[term])}")
            scrape_for_term(
                context=context,
                term=term,
                options=grouped[term],
                limit=args.limit,
                base_output=output_dir,
            )

        browser.close()


if __name__ == "__main__":
    main()
