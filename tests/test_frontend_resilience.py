"""SARTHI — Frontend API Connection & Resilience Test Suite

Exhaustive verification of frontend resilience requirements:
1. API URL prefixing exactly once (idempotent prefixing on strings, URLs, repeated calls).
2. External URL exclusion (e.g. OpenAI, Google Fonts, third-party CDNs).
3. Local development fallback (relative /api paths preserved when no base is configured).
4. Fetch option preservation (method, headers, body, credentials, AbortSignal, mode, cache).
5. SSE / streaming compatibility (verifying ReadableStream / stream response body is untouched).
6. Empty and invalid JSON responses (empty string, whitespace, malformed JSON).
7. HTTP error responses:
   - 401 Unauthorized (JSON error message vs empty/HTML fallback)
   - 403 Forbidden (JSON error message vs empty/HTML fallback)
   - 429 Rate Limit (JSON vs plain text)
   - 500 Internal Server Error (JSON vs HTML crash page)
   - 502 Bad Gateway, 503 Service Unavailable, 504 Gateway Timeout
8. Network failure (TypeError 'Failed to fetch', AbortError, NetworkError, CORS failure).
"""

import os
import subprocess
import unittest

EXPECTED_DISCONNECTED_MSG = "SARTHI's cloud backend is not connected yet. Please try again after deployment."


class TestFrontendResilienceSuite(unittest.TestCase):
    """Exhaustive test suite for SARTHI frontend API connection & resilience."""

    @classmethod
    def setUpClass(cls):
        cls.repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cls.app_js_path = os.path.join(cls.repo_root, "web", "app.js")
        cls.index_html_path = os.path.join(cls.repo_root, "web", "index.html")

        assert os.path.isfile(cls.app_js_path), "web/app.js must exist"
        assert os.path.isfile(cls.index_html_path), "web/index.html must exist"

    def test_meta_tag_present_in_index_html(self):
        """Verify web/index.html includes the meta tag for API base URL injection without placeholder URLs."""
        with open(self.index_html_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn('<meta name="sarthi-api-base" content="">', content)
        # Ensure no placeholder or hardcoded backend URL exists in index.html
        self.assertNotIn('content="http://localhost:5000"', content)
        self.assertNotIn('content="https://sarthi-backend', content)

    def test_app_js_contains_resilience_helpers(self):
        """Verify web/app.js exports and contains all required resilience helpers."""
        with open(self.app_js_path, "r", encoding="utf-8") as f:
            code = f.read()

        self.assertIn("function getApiBaseUrl()", code)
        self.assertIn("function resolveApiUrl(url)", code)
        self.assertIn("async function safeParseApiResponse(res)", code)
        self.assertIn("function sanitizeErrorMessage(err)", code)
        self.assertIn(EXPECTED_DISCONNECTED_MSG, code)

    def test_node_execution_comprehensive_resilience_suite(self):
        """Execute exhaustive suite in Node.js runtime verifying all critical points."""
        node_test_script = f"""
// Setup realistic browser globals for Node.js test runner
global.window = {{
    speechSynthesis: null,
    location: {{ origin: 'https://sarthi-bl9.pages.dev' }},
    addEventListener: () => {{}},
    removeEventListener: () => {{}},
    fetch: async () => {{}}
}};
const domRegistry = {{}};
global.document = {{
    addEventListener: () => {{}},
    removeEventListener: () => {{}},
    querySelector: () => null,
    querySelectorAll: () => [],
    getElementById: (id) => {{
        if (!domRegistry[id]) {{
            domRegistry[id] = {{
                id: id,
                className: '',
                textContent: '',
                style: {{}},
                classList: {{ add: () => {{}}, remove: () => {{}}, toggle: () => {{}} }},
                appendChild: () => {{}},
                setAttribute: () => {{}},
                addEventListener: () => {{}}
            }};
        }}
        return domRegistry[id];
    }},
    createElement: (tag) => ({{
        tagName: tag,
        className: '',
        textContent: '',
        style: {{}},
        classList: {{ add: () => {{}}, remove: () => {{}}, toggle: () => {{}} }},
        appendChild: () => {{}},
        setAttribute: () => {{}}
    }})
}};
global.localStorage = {{
    getItem: () => null,
    setItem: () => {{}},
    removeItem: () => {{}}
}};
global.sessionStorage = {{
    getItem: () => null,
    setItem: () => {{}},
    removeItem: () => {{}}
}};
global.navigator = {{ userAgent: 'node' }};

const app = require({repr(self.app_js_path.replace(os.sep, '/'))});

const {{
    getApiBaseUrl,
    resolveApiUrl,
    safeParseApiResponse,
    sanitizeErrorMessage,
    BACKEND_NOT_CONNECTED_MSG
}} = app;

const assert = require('assert');

(async () => {{
    const BACKEND_BASE = 'https://sarthi-cloud-run-xyz.a.run.app';

    // =========================================================================
    // 1. Point 1 & 3: Local Development Fallback
    // =========================================================================
    delete global.window.SARTHI_API_BASE;
    global.document.querySelector = () => null;

    assert.strictEqual(getApiBaseUrl(), '', 'Default base URL must be empty');
    assert.strictEqual(resolveApiUrl('/api/command'), '/api/command', 'Local dev must preserve relative /api/command');
    assert.strictEqual(resolveApiUrl('/api/status'), '/api/status', 'Local dev must preserve relative /api/status');
    assert.strictEqual(resolveApiUrl('style.css'), 'style.css', 'Local dev must preserve relative non-api assets');

    // =========================================================================
    // 2. Point 2: API URL Prefixing Exactly Once (Idempotency)
    // =========================================================================
    global.window.SARTHI_API_BASE = BACKEND_BASE;
    assert.strictEqual(getApiBaseUrl(), BACKEND_BASE);

    // Initial prefix
    const prefixed1 = resolveApiUrl('/api/command');
    assert.strictEqual(prefixed1, `${{BACKEND_BASE}}/api/command`);

    // Repeated call on already-prefixed URL must NOT prefix again
    const prefixed2 = resolveApiUrl(prefixed1);
    assert.strictEqual(prefixed2, `${{BACKEND_BASE}}/api/command`, 'Prefixing must be idempotent');

    // Triple call
    assert.strictEqual(resolveApiUrl(prefixed2), `${{BACKEND_BASE}}/api/command`);

    // Same-origin URL from Request / URL object on pages.dev
    const sameOriginUrl = `https://sarthi-bl9.pages.dev/api/status`;
    const resolvedOrigin = resolveApiUrl(sameOriginUrl);
    assert.strictEqual(resolvedOrigin, `${{BACKEND_BASE}}/api/status`, 'Same-origin /api/ must resolve to backend');

    // Repeated call on resolved same-origin URL
    assert.strictEqual(resolveApiUrl(resolvedOrigin), `${{BACKEND_BASE}}/api/status`);

    // Trailing slash normalization in base URL
    global.window.SARTHI_API_BASE = `${{BACKEND_BASE}}///`;
    assert.strictEqual(getApiBaseUrl(), BACKEND_BASE);
    assert.strictEqual(resolveApiUrl('/api/command'), `${{BACKEND_BASE}}/api/command`);
    global.window.SARTHI_API_BASE = BACKEND_BASE;

    // =========================================================================
    // 3. Point 4: External URL and Non-API URL Exclusion
    // =========================================================================
    const externalUrls = [
        'https://api.openai.com/v1/chat/completions',
        'https://fonts.googleapis.com/css2?family=Inter',
        'https://cdn.jsdelivr.net/npm/chart.js',
        'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
    ];
    for (const ext of externalUrls) {{
        assert.strictEqual(resolveApiUrl(ext), ext, `External URL must remain untouched: ${{ext}}`);
    }}

    const nonApiPaths = [
        'style.css',
        '/favicon.png',
        '/sarthi-logo.png',
        'apple-touch-icon.png',
        '/data/sample.csv'
    ];
    for (const nonApi of nonApiPaths) {{
        assert.strictEqual(resolveApiUrl(nonApi), nonApi, `Non-API path must remain untouched: ${{nonApi}}`);
    }}

    // =========================================================================
    // 4. Point 5: Fetch Option Preservation
    // =========================================================================
    let interceptedResource = null;
    let interceptedInit = null;

    global.window._sarthiOriginalFetch = async (resource, init) => {{
        interceptedResource = resource;
        interceptedInit = init;
        return {{
            status: 200,
            ok: true,
            headers: {{ get: (k) => k.toLowerCase() === 'content-type' ? 'application/json' : null }},
            text: async () => JSON.stringify({{ success: true }})
        }};
    }};

    // Verify global fetch wrapper preserves all options
    const dummyController = {{ signal: 'mock-signal-123' }};
    const testOptions = {{
        method: 'POST',
        headers: {{
            'Content-Type': 'application/json',
            'Authorization': 'Bearer test-tenant-token-xyz',
            'X-Company-ID': 'comp_test_123'
        }},
        body: JSON.stringify({{ test_key: 'value' }}),
        credentials: 'include',
        mode: 'cors',
        signal: dummyController.signal
    }};

    await global.window.fetch('/api/command', testOptions);

    assert.strictEqual(interceptedResource, `${{BACKEND_BASE}}/api/command`, 'Resource must be resolved to backend');
    assert.strictEqual(interceptedInit.method, 'POST');
    assert.strictEqual(interceptedInit.headers['Authorization'], 'Bearer test-tenant-token-xyz');
    assert.strictEqual(interceptedInit.headers['X-Company-ID'], 'comp_test_123');
    assert.strictEqual(interceptedInit.body, JSON.stringify({{ test_key: 'value' }}));
    assert.strictEqual(interceptedInit.credentials, 'include');
    assert.strictEqual(interceptedInit.mode, 'cors');
    assert.strictEqual(interceptedInit.signal, 'mock-signal-123');

    // =========================================================================
    // 5. Point 6: SSE & Streaming Compatibility
    // =========================================================================
    let streamReaderInvoked = false;
    const mockStreamChunks = ['chunk-1: data', 'chunk-2: more-data'];
    let chunkIdx = 0;

    global.window._sarthiOriginalFetch = async (resource, init) => {{
        return {{
            status: 200,
            ok: true,
            headers: {{ get: (k) => k.toLowerCase() === 'content-type' ? 'text/event-stream' : null }},
            body: {{
                getReader: () => ({{
                    read: async () => {{
                        streamReaderInvoked = true;
                        if (chunkIdx < mockStreamChunks.length) {{
                            return {{ value: Buffer.from(mockStreamChunks[chunkIdx++]), done: false }};
                        }}
                        return {{ value: undefined, done: true }};
                    }}
                }})
            }}
        }};
    }};

    const streamRes = await global.window.fetch('/api/stream');
    assert.strictEqual(typeof streamRes.body.getReader, 'function', 'Fetch interceptor must preserve response body stream');
    const reader = streamRes.body.getReader();
    const chunk1 = await reader.read();
    assert.strictEqual(chunk1.value.toString(), 'chunk-1: data');
    assert.strictEqual(streamReaderInvoked, true, 'Stream reader must be directly usable');

    // =========================================================================
    // 6. Point 7: safeParseApiResponse Matrix
    // =========================================================================

    // 6.1 Valid JSON Success
    const validSuccess = {{
        status: 200,
        ok: true,
        headers: {{ get: () => 'application/json' }},
        text: async () => JSON.stringify({{ action: 'catalogue_list', items: [1, 2, 3] }})
    }};
    const parsedSuccess = await safeParseApiResponse(validSuccess);
    assert.strictEqual(parsedSuccess.action, 'catalogue_list');
    assert.strictEqual(parsedSuccess.items.length, 3);

    // 6.2 Valid JSON Error (e.g. 400 Bad Request)
    const valid400 = {{
        status: 400,
        ok: false,
        headers: {{ get: () => 'application/json' }},
        text: async () => JSON.stringify({{ error: 'Missing mandatory command field' }})
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(valid400),
        (err) => err.message === 'Missing mandatory command field' && err.status === 400
    );

    // 6.3 Empty body (HTTP 405 Cloudflare Pages rejection)
    const empty405 = {{
        status: 405,
        ok: false,
        headers: {{ get: () => 'text/html' }},
        text: async () => ''
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(empty405),
        {{ message: BACKEND_NOT_CONNECTED_MSG }}
    );

    // 6.4 Whitespace-only body
    const whitespace405 = {{
        status: 405,
        ok: false,
        headers: {{ get: () => 'text/plain' }},
        text: async () => '   \\n\\t  '
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(whitespace405),
        {{ message: BACKEND_NOT_CONNECTED_MSG }}
    );

    // 6.5 HTML Fallback (Cloudflare Pages SPA 200 index.html)
    const htmlSpa200 = {{
        status: 200,
        ok: true,
        headers: {{ get: () => 'text/html; charset=utf-8' }},
        text: async () => '<!DOCTYPE html><html><head><title>SARTHI</title></head><body></body></html>'
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(htmlSpa200),
        {{ message: BACKEND_NOT_CONNECTED_MSG }}
    );

    // 6.6 401 Unauthorized with JSON
    const auth401Json = {{
        status: 401,
        ok: false,
        headers: {{ get: () => 'application/json' }},
        text: async () => JSON.stringify({{ error: 'Session token expired. Re-authentication required.' }})
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(auth401Json),
        (err) => err.message === 'Session token expired. Re-authentication required.' && err.status === 401
    );

    // 6.7 401 Unauthorized with empty/HTML body (cloud gateway drop)
    const auth401Empty = {{
        status: 401,
        ok: false,
        headers: {{ get: () => 'text/html' }},
        text: async () => ''
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(auth401Empty),
        (err) => err.message === 'Authentication required. Please sign in.' && err.status === 401
    );

    // 6.8 403 Forbidden with JSON
    const auth403Json = {{
        status: 403,
        ok: false,
        headers: {{ get: () => 'application/json' }},
        text: async () => JSON.stringify({{ error: 'Tenant isolation violation: cross-company access prohibited.' }})
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(auth403Json),
        (err) => err.message === 'Tenant isolation violation: cross-company access prohibited.' && err.status === 403
    );

    // 6.9 403 Forbidden with empty/HTML body
    const auth403Empty = {{
        status: 403,
        ok: false,
        headers: {{ get: () => 'text/html' }},
        text: async () => '<html>403 Forbidden</html>'
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(auth403Empty),
        (err) => err.message.includes('permission') && err.status === 403
    );

    // 6.10 429 Rate Limit with JSON
    const rate429Json = {{
        status: 429,
        ok: false,
        headers: {{ get: () => 'application/json' }},
        text: async () => JSON.stringify({{ error: 'Exceeded 60 requests per minute quota.' }})
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(rate429Json),
        (err) => err.message === 'Exceeded 60 requests per minute quota.' && err.status === 429
    );

    // 6.11 429 Rate Limit with plain text
    const rate429Text = {{
        status: 429,
        ok: false,
        headers: {{ get: () => 'text/plain' }},
        text: async () => 'Too Many Requests'
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(rate429Text),
        (err) => err.status === 429
    );

    // 6.12 500 Server Error with JSON details
    const server500Json = {{
        status: 500,
        ok: false,
        headers: {{ get: () => 'application/json' }},
        text: async () => JSON.stringify({{ error: 'PostgreSQL connection timeout in pool' }})
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(server500Json),
        (err) => err.message === 'PostgreSQL connection timeout in pool' && err.status === 500
    );

    // 6.13 500 Server Error with HTML crash page
    const server500Html = {{
        status: 500,
        ok: false,
        headers: {{ get: () => 'text/html' }},
        text: async () => '<h1>500 Internal Server Error</h1>'
    }};
    await assert.rejects(
        async () => await safeParseApiResponse(server500Html),
        {{ message: BACKEND_NOT_CONNECTED_MSG }}
    );

    // 6.14 502 / 503 / 504 Gateway & Infrastructure Errors
    for (const code of [502, 503, 504]) {{
        const gatewayErr = {{
            status: code,
            ok: false,
            headers: {{ get: () => 'text/html' }},
            text: async () => `Gateway Error ${{code}}`
        }};
        await assert.rejects(
            async () => await safeParseApiResponse(gatewayErr),
            {{ message: BACKEND_NOT_CONNECTED_MSG }},
            `Status ${{code}} must map to BACKEND_NOT_CONNECTED_MSG`
        );
    }}

    // =========================================================================
    // 7. Point 8 & 9: Technical Error Masking & Network Failures
    // =========================================================================
    const technicalErrors = [
        "Failed to execute 'json' on 'Response': Unexpected end of JSON input",
        "SyntaxError: Unexpected token '<', \\"<!DOCTYPE \\"... is not valid JSON",
        "TypeError: Failed to fetch",
        "NetworkError when attempting to fetch resource",
        "TypeError: Network request failed",
        "AbortError: The user aborted a request.",
        "Error: Load failed",
        "Error: cross-origin request blocked by CORS policy"
    ];

    for (const tech of technicalErrors) {{
        const sanitized = sanitizeErrorMessage(new Error(tech));
        assert.strictEqual(
            sanitized,
            BACKEND_NOT_CONNECTED_MSG,
            `Technical error '${{tech}}' must be masked from user chat`
        );
    }}

    // Ensure legitimate business messages are NOT destroyed
    const businessErrors = [
        "Product SKU-999 not found in catalogue",
        "Invalid date range selected for BI sales report",
        "Dataset ds_123 has already been archived"
    ];
    for (const biz of businessErrors) {{
        assert.strictEqual(sanitizeErrorMessage(new Error(biz)), biz);
    }}

    // =========================================================================
    // 8. Point 8 & 10: End-to-End Status Polling & Cloudflare Simulation
    // =========================================================================
    const {{ fetchSystemStatus, handleStatusFailure }} = app;

    // Simulate Cloudflare Pages returning index.html for /api/status
    global.window._sarthiOriginalFetch = async (url) => {{
        return {{
            status: 200,
            ok: true,
            headers: {{ get: () => 'text/html; charset=utf-8' }},
            text: async () => '<!DOCTYPE html><html><body>index</body></html>'
        }};
    }};

    // Call fetchSystemStatus 3 times to reach failure threshold
    await fetchSystemStatus();
    await fetchSystemStatus();
    await fetchSystemStatus();

    const systemStatusBadge = global.document.getElementById('systemStatusBadge');
    const statusText = global.document.getElementById('statusText');
    const footerStatus = global.document.getElementById('footerStatus');

    assert.strictEqual(systemStatusBadge.className, 'status-badge offline');
    assert.strictEqual(statusText.textContent, 'SYSTEM OFFLINE');
    assert.strictEqual(footerStatus.textContent, 'STATUS: OFFLINE / DISCONNECTED');

    console.log('ALL_EXHAUSTIVE_RESILIENCE_TESTS_PASSED');
}})().catch(err => {{
    console.error('EXHAUSTIVE_TEST_FAILED:', err);
    process.exit(1);
}});
"""
        result = subprocess.run(
            ["node", "-e", node_test_script],
            capture_output=True,
            text=True,
            timeout=20
        )
        self.assertEqual(result.returncode, 0, f"Node script failed:\n{result.stderr}\n{result.stdout}")
        self.assertIn("ALL_EXHAUSTIVE_RESILIENCE_TESTS_PASSED", result.stdout)


if __name__ == "__main__":
    unittest.main()
