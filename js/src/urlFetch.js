const MAX_RETRIES = 3;
const INITIAL_RETRY_DELAY_MS = 200;

let leaving = false;
let resetTimer = null;

if (typeof window !== 'undefined' && window.addEventListener) {
    window.addEventListener('beforeunload', () => {
        leaving = true;
        clearTimeout(resetTimer);
        resetTimer = setTimeout(() => { leaving = false; }, 1000);
    });
    window.addEventListener('pagehide', () => {
        clearTimeout(resetTimer);
        leaving = true;
    });
    window.addEventListener('pageshow', () => {
        clearTimeout(resetTimer);
        leaving = false;
    });
}

/* The text at url, or null once isStale() or the page is leaving. Retries errors
 * that can pass: network errors, 408, 429 and 5xx. */
export async function fetchText(url, isStale, attempt = 0) {
    let retryable = true;
    try {
        const r = await fetch(url);
        if (r.ok) return await r.text();
        retryable = r.status === 408 || r.status === 429 || r.status >= 500;
        throw new Error(`Failed to fetch ${url}: ${r.status}`);
    } catch (err) {
        if (isStale() || leaving) return null;
        if (!retryable || attempt >= MAX_RETRIES) throw err;
    }
    await new Promise(resolve => setTimeout(resolve, INITIAL_RETRY_DELAY_MS * (2 ** attempt)));
    return isStale() || leaving ? null : fetchText(url, isStale, attempt + 1);
}

export function logFetchError(err) {
    if (!leaving) {
        console.error(err);
    }
}
