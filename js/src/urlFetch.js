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

function isRetryableStatus(status) {
    return status === 408 || status === 429 || status >= 500;
}

export function fetchText(url, isStale = () => false) {
    const attemptFetch = (attempt, delayMs) => {
        if (isStale() || (attempt > 0 && leaving)) {
            return Promise.resolve(null);
        }
        return fetch(url)
            .then((r) => {
                if (r.ok) {
                    return r.text();
                }
                const err = new Error(`Failed to fetch ${url}: ${r.status}`);
                err.retryable = isRetryableStatus(r.status);
                return Promise.reject(err);
            })
            .catch((err) => {
                if (isStale() || leaving) {
                    return null;
                }
                const retryable = err && typeof err.retryable === 'boolean' ? err.retryable : true;
                if (!retryable || attempt >= MAX_RETRIES) {
                    return Promise.reject(err);
                }
                return new Promise(resolve => setTimeout(resolve, delayMs))
                    .then(() => attemptFetch(attempt + 1, delayMs * 2));
            });
    };
    return attemptFetch(0, INITIAL_RETRY_DELAY_MS);
}

export function logFetchError(err) {
    if (!leaving) {
        console.error(err);
    }
}
