/* eslint camelcase: off */
import {
    WidgetModel,
} from '@jupyter-widgets/base';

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
        this.on('change:template_url change:esm_module', () => this.loadTemplateUrl());
        this.loadTemplateUrl();
    }

    getTemplate() {
        const template = this.get('template');
        return template != null ? template : this._urlTemplate;
    }

    loadTemplateUrl() {
        const url = this.get('template_url');
        const hadUrl = this._urlTemplate != null;
        this._urlTemplate = null;
        if (!url || this.get('esm_module')) {
            if (hadUrl) this.trigger('change:template');
            return;
        }
        fetch(url)
            .then(r => (r.ok ? r.text() : Promise.reject(new Error(`Failed to fetch ${url}: ${r.status}`))))
            .then((text) => {
                if (this.get('template_url') === url && !this.get('esm_module')) {
                    this._urlTemplate = text;
                    this.trigger('change:template');
                }
            })
            .catch(err => console.error(err));
    }
}

TemplateModel.serializers = {
    ...WidgetModel.serializers,
};
