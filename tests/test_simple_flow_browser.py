"""The entry page leads to a working story on desktop and mobile."""
from pathlib import Path
import json

import pytest

from minifmt.domain import decode_rows, infer_contract
from test_examples_flow import base_url, browser, page, pw

OUTPUT = Path(__file__).resolve().parents[1] / "output" / "playwright"


@pytest.mark.parametrize('language', ['es', 'en'])
@pytest.mark.parametrize('width', [390, 1440])
@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_hero_explains_the_format_change_without_overflow(page, base_url, language, width, theme):
    page.set_viewport_size({'width': width, 'height': 900})
    page.emulate_media(color_scheme=theme, reduced_motion='reduce')
    page.goto(base_url + '/')
    page.locator(f'[data-lang-btn="{language}"]').click()
    mini = page.locator(".example-mini pre")
    pw.expect(mini).to_be_visible()
    compact = mini.inner_text()
    page.locator("#view-mini").focus()
    page.keyboard.press("ArrowRight")
    pw.expect(page.locator(".example-schema")).to_be_visible()
    fields = page.locator(".editor-fields code").all_inner_texts()
    page.keyboard.press("ArrowRight")
    original = page.locator(".example-json pre")
    pw.expect(original).to_be_visible()
    expected = json.loads(original.inner_text())
    last_field = "titulo" if language == "es" else "title"
    contract = infer_contract([expected], "ticket")
    assert decode_rows(compact, contract, last_text_field=last_field, expected_records=2) == expected
    assert fields == list(expected[0])
    assert len(compact) < len(original.inner_text())
    assert page.locator(".example-output").is_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    next_step = page.locator("[data-example-next]")
    next_step.click()
    pw.expect(mini).to_be_visible()
    next_step.click()
    pw.expect(page.locator("#view-schema")).to_be_checked()
    next_step.click()
    pw.expect(original).to_be_visible()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(OUTPUT / f'hero-{language}-{theme}-{width}.png'))


def test_landing_leads_to_the_real_recorded_workflow(page, base_url):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    page.goto(base_url + "/")
    pw.expect(page.locator("h1")).to_contain_text("El mismo JSON")
    assert page.locator('#prueba-tokens').get_attribute('open') is None
    assert page.locator('#flujo-animado').get_attribute('open') is None
    page.screenshot(path=str(OUTPUT / "landing-overview.png"))
    page.locator('#flujo-animado > summary').click()
    page.locator('[data-dv-goto="5"]').click()
    pw.expect(page.locator('[data-dv-cap]')).to_contain_text('El parser entrega')
    pw.expect(page.locator('[data-dv-body]')).to_contain_text('JSON listo para guardar')
    page.locator('[data-dv-toggle]').click()
    page.locator('[data-lang-btn="en"]').click()
    page.locator('#flujo-animado > summary').click()
    page.locator('[data-dv-goto="5"]').click()
    pw.expect(page.locator('[data-dv-cap]')).to_contain_text('The parser returns')
    page.locator('[data-lang-btn="es"]').click()
    page.screenshot(path=str(OUTPUT / "landing-simple-desktop.png"), full_page=True)
    page.locator('.hero a[href="/flujo/"]').click()
    page.locator('#story-run').click()
    pw.expect(page.locator('#story-status')).to_have_text('20 tickets válidos. JSON listo para usar.')
    assert page.locator('#story-steps li').count() == 6
    page.locator('#story-output summary').click()
    data = json.loads(page.locator('#story-json').inner_text())
    assert len(data) == 20 and data[2]['id'] == 3
    page.screenshot(path=str(OUTPUT / "flow-simple-desktop.png"), full_page=True)
    page.reload()
    assert page.locator('#story-runs li').count() == 1
    page.locator('[data-lang-btn="en"]').click()
    page.locator('#story-run').click()
    pw.expect(page.locator('#story-status')).to_have_text('20 valid tickets. JSON ready to use.')


def test_story_on_mobile_with_reduced_motion_and_keyboard(page, base_url):
    page.set_viewport_size({'width':390,'height':844})
    page.emulate_media(reduced_motion='reduce')
    page.goto(base_url + '/flujo/')
    button=page.locator('#story-next')
    for _ in range(6):
        button.focus()
        button.press('Enter')
    pw.expect(page.locator('#story-output')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.screenshot(path=str(OUTPUT / 'flow-simple-mobile.png'), full_page=True)


def test_landing_mobile_has_no_overflow_and_installation_is_copyable(page, base_url):
    page.set_viewport_size({'width':390,'height':844})
    page.goto(base_url + '/')
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    pw.expect(page.locator('#instalar .cmd code').last).to_have_text('mini setup')
    page.emulate_media(reduced_motion='reduce')
    page.reload()
    page.locator('#flujo-animado > summary').click()
    page.locator('[data-dv-goto="5"]').click()
    pw.expect(page.locator('[data-dv-body]')).to_contain_text('JSON listo para guardar')
    assert page.locator('#demo-playground').get_attribute('data-playing') != '1'
    page.screenshot(path=str(OUTPUT / 'landing-simple-mobile.png'), full_page=True)


def test_home_sample_uses_sakuga_with_a_native_reduced_motion_control(page, base_url):
    page.emulate_media(reduced_motion="no-preference")
    page.goto(base_url + "/")
    try_button = page.locator('.hero a[href="/playground/"]')
    try_button.focus()
    pw.expect(try_button).to_have_css("outline-width", "2px")
    animated = page.locator("sakuga-button[data-example-next]")
    animated.get_by_role("button", name="Ver validación").click()
    pw.expect(page.locator(".example-schema")).to_be_visible()
    pw.expect(page.locator("canvas.sakuga-fx")).to_have_count(1)

    page.emulate_media(reduced_motion="reduce")
    native = page.locator("button[data-example-next]")
    native.press("Enter")
    pw.expect(page.locator(".example-json")).to_be_visible()
    pw.expect(animated).to_have_count(0)


def test_benchmarks_show_one_comparison_and_open_the_linked_measurements(page, base_url):
    page.set_viewport_size({"width": 375, "height": 844})
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url + "/")
    assert page.locator(".cost-figure").count() == 1
    assert page.locator("table").count() == 0
    pw.expect(page.locator(".cost-figure")).to_contain_text("Tokens para los mismos 3.630 registros")
    pw.expect(page.locator(".cost-bars li")).to_have_count(3)
    page.locator(".proof-actions > a").click()
    nativo = page.locator("#esquema-nativo")
    pw.expect(nativo.locator(".val-native-value")).to_have_text("5,1 %", use_inner_text=True)
    pw.expect(nativo.locator("table")).to_be_hidden()
    assert nativo.locator("details").count() == 1
    assert page.locator("#otras-pruebas").get_attribute("open") is None
    assert page.locator(".val-group[open]").count() == 0
    nativo.locator("#nativo-costo").press("ArrowRight")
    pw.expect(nativo.locator("#nativo-salida")).to_be_checked()
    pw.expect(nativo.locator(".val-native-value")).to_have_text("39,4 %", use_inner_text=True)
    pw.expect(nativo.locator(".cost-label strong").first).to_have_text("2.834", use_inner_text=True)
    nativo.locator("summary").press("Enter")
    pw.expect(nativo.locator("table")).to_be_visible()
    pw.expect(nativo.locator("thead th")).to_have_count(4)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(base_url + "/validacion/")
    assert page.locator(".val-group[open]").count() == 0
    page.locator("#otras-pruebas > summary").click()
    page.locator("#compresion-entrada > summary").click()
    page.locator('a[href="#transporte-adaptativo"]').click()
    pw.expect(page.locator("#transporte-adaptativo table")).to_be_visible()
    assert page.locator(".val-group[open]").count() == 1
    page.goto(base_url + "/validacion/#lotes-texto")
    pw.expect(page.locator("#lotes-texto table")).to_be_visible()
    assert page.locator("#generacion-nube").get_attribute("open") is not None
    page.goto(base_url + "/validacion/#reparacion-filas")
    pw.expect(page.locator("#reparacion-filas table")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_benchmark_selection_has_a_spring_and_respects_reduced_motion(page, base_url):
    page.emulate_media(reduced_motion="no-preference")
    page.goto(base_url + "/validacion/#esquema-nativo")
    indicator = page.locator(".val-native-selection")
    assert indicator.evaluate("el => el.getAnimations().length") == 0

    animation_frames = page.locator("#nativo-salida").evaluate("""radio => {
        radio.click();
        const indicator = document.querySelector('.val-native-selection');
        return indicator.getAnimations()[0]?.effect.getKeyframes().length || 0;
    }""")
    assert animation_frames > 2
    pw.expect(page.locator("#nativo-salida")).to_be_checked()

    page.emulate_media(reduced_motion="reduce")
    page.locator('label[for="nativo-costo"]').click()
    pw.expect(page.locator("#nativo-costo")).to_be_checked()
    assert indicator.evaluate("el => el.getAnimations().length") == 0


def test_landing_interactive_labs_download_and_tabs(page, base_url):
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url + "/")
    hero_dl = page.locator('.hero a[download][href^="/downloads/mini-format-"]')
    pw.expect(hero_dl).to_be_visible()
    assert hero_dl.get_attribute("href").endswith(".zip")

    # Token X-Ray compactor
    xray_count = page.locator("[data-xray-count]")
    pw.expect(xray_count).to_have_text("443")
    page.locator("#xray-toggle").click()
    pw.expect(xray_count).to_have_text("182")
    pw.expect(page.locator("[data-xray-mini]")).to_be_visible()
    page.locator('[data-xray-preset="users"]').click()
    pw.expect(xray_count).to_have_text("38.442")

    # max_tokens cutoff simulator
    cutoff = page.locator("#cutoff-range")
    cutoff.fill("65")
    cutoff.dispatch_event("input")
    pw.expect(page.locator("#cutoff-pct")).to_have_text("65%")
    pw.expect(page.locator("#cutoff-json-stat")).to_have_text("0 / 20")
    pw.expect(page.locator("#cutoff-mini-stat")).to_have_text("13 / 20")

    # Line-art pipeline station buttons
    page.locator('[data-pipe-stage="2"]').click()
    pw.expect(page.locator("#pipe-detail")).to_contain_text("repair.py")

    # Integration & install tabs via keyboard
    stack_first = page.locator('.stack-tabs [role="tab"]').first
    stack_first.focus()
    stack_first.press("ArrowRight")
    pw.expect(page.locator("#stack-cli")).to_be_visible()
    inst_first = page.locator('.install-tabs [role="tab"]').first
    inst_first.focus()
    inst_first.press("ArrowRight")
    pw.expect(page.locator("#inst-pip")).to_be_visible()

    # Mobile 360px zero overflow in ES & EN
    for route in ("/", "/en/"):
        page.set_viewport_size({"width": 360, "height": 800})
        page.goto(base_url + route)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), route

    # #demo-playground wraps cleanly at desktop (1440px) & mobile (390px) across all 6 steps
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 800})
        page.goto(base_url + "/")
        page.locator("#flujo-animado summary").click()
        pw.expect(page.locator("#demo-playground")).to_be_visible()
        for step in range(6):
            page.locator(f'[data-dv-goto="{step}"]').click()
            pw.expect(page.locator("[data-dv-body] .dv-item").first).to_be_visible()
            overflow = page.locator("[data-dv-body]").evaluate("el => el.scrollWidth > el.clientWidth")
            assert not overflow, f"dv-body overflow at width={width} step={step}"


