/* eslint camelcase: off */
import {
    WidgetModel,
} from '@jupyter-widgets/base';
import { fetchText, logFetchError } from './urlFetch';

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
        this._urlTemplate = null;
        this._urlFetchId = 0;
        this._destroyed = false;
        this.once('destroy', () => { this._destroyed = true; });
        this.on('change:template_url change:esm_module', () => this.loadTemplateUrl());
        this.loadTemplateUrl();
    }

    getTemplate() {
        const template = this.get('template');
        return template != null ? template : this._urlTemplate;
    }

    /**
     * Fetch template_url into _urlTemplate instead of setting the synced
     * `template` trait (which would risk syncing the source back to Python).
     * trigger('change:template') is a local Backbone event only: it does not
     * call save_changes() or send anything to the backend, it only wakes the
     * frontend VueTemplateRenderer listeners to re-render with getTemplate().
     */
    loadTemplateUrl() {
        this._urlFetchId += 1;
        const fetchId = this._urlFetchId;
        const url = this.get('template_url');
        const hadUrl = this._urlTemplate != null;
        this._urlTemplate = null;
        if (!url || this.get('esm_module')) {
            if (hadUrl) this.trigger('change:template');
            return;
        }
        const isStale = () => this._destroyed
            || this._urlFetchId !== fetchId
            || this.get('template_url') !== url
            || Boolean(this.get('esm_module'));
        fetchText(url, isStale)
            .then((text) => {
                if (text != null && !isStale()) {
                    this._urlTemplate = text;
                    this.trigger('change:template');
                }
            })
            .catch(logFetchError);
    }
}

TemplateModel.serializers = {
    ...WidgetModel.serializers,
};
