/* eslint camelcase: off */
import {
    WidgetModel,
} from '@jupyter-widgets/base';

export function syncUrlAttribute(model, urlAttr, textAttr, fallbackEvent) {
    let seq = 0;
    let loadingUrl = null;
    let fetched = null;
    const load = () => {
        const url = model.get(urlAttr);
        if (!url || model.get(textAttr) != null || model.get('esm_module')) {
            loadingUrl = null;
            return;
        }
        if (loadingUrl === url) return;
        loadingUrl = url;
        seq += 1;
        const id = seq;
        fetch(url)
            .then(r => (r.ok ? r.text() : Promise.reject(new Error(`HTTP ${r.status}`))))
            .then((text) => {
                if (seq === id && model.get(urlAttr) === url && model.get(textAttr) == null) {
                    loadingUrl = null;
                    fetched = text;
                    model.set(textAttr, text);
                }
            })
            .catch(() => {
                if (seq === id && model.get(urlAttr) === url && model.get(textAttr) == null) {
                    loadingUrl = null;
                    if (model.comm) model.send({ event: fallbackEvent, url });
                }
            });
    };
    model.on(`change:${urlAttr}`, () => {
        const lock = model._state_lock;
        const explicit = lock && Object.prototype.hasOwnProperty.call(lock, textAttr);
        if (fetched !== null && model.get(textAttr) === fetched && !explicit) {
            fetched = null;
            model.set(textAttr, null);
        }
        load();
    });
    model.on(`change:${textAttr} change:esm_module`, load);
    model.on('destroy', () => { seq += 1; loadingUrl = null; });
    load();
}

export
class TemplateModel extends WidgetModel {
    defaults() {
        return {
            ...super.defaults(),
            ...{
                _model_name: 'TemplateModel',
                template: null,
                template_url: null,
                source_url: null,
                esm_module: null,
                esm_export: null,
            },
        };
    }

    initialize(attributes, options) {
        super.initialize(attributes, options);
        syncUrlAttribute(this, 'template_url', 'template', 'template_fallback');
    }
}

TemplateModel.serializers = {
    ...WidgetModel.serializers,
};
