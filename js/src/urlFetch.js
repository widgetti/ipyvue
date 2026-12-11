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

export function logFetchError(err) {
    if (!leaving) {
        console.error(err);
    }
}
