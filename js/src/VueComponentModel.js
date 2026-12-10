/* eslint camelcase: off */
import { DOMWidgetModel } from '@jupyter-widgets/base';
import Vue from 'vue';
import httpVueLoader from './httpVueLoader';
import { TemplateModel } from './Template';
import { logFetchError } from './urlFetch';

export class VueComponentModel extends DOMWidgetModel {
    defaults() {
        return {
            ...super.defaults(),
            ...{
                _model_name: 'VueComponentModel',
                _model_module: 'jupyter-vue',
                _model_module_version: '^0.0.3',
                name: null,
                component: null,
                component_url: null,
            },
        };
    }

    getComponent() {
        return this.get('component') || this._urlComponent || '';
    }

    constructor(...args) {
        super(...args);
        this._urlComponent = null;

        const [, { widget_manager }] = args;

        const name = this.get('name');
        Vue.component(name, httpVueLoader(this.getComponent()));
        this.on('change:component', () => {
            Vue.component(name, httpVueLoader(this.getComponent()));

            (async () => {
                const models = await Promise.all(Object.values(widget_manager._models));
                const componentModels = models
                    .filter(model => model instanceof VueComponentModel);

                const affectedComponents = [];

                function re(searchName) {
                    return new RegExp(`\\<${searchName}[ />\n]`, 'g');
                }

                function find_usage(searchName) {
                    affectedComponents.push(searchName);
                    componentModels
                        .filter(model => model.getComponent().match(re(searchName)))
                        .forEach((model) => {
                            const cname = model.get('name');
                            if (!affectedComponents.includes(cname)) {
                                find_usage(cname);
                            }
                        });
                }

                find_usage(name);

                const affectedTemplateModels = models
                    .filter(model => model instanceof TemplateModel
                        && model.getTemplate()
                        && affectedComponents.some(cname => model.getTemplate().match(re(cname))));

                affectedTemplateModels.forEach(model => model.trigger('change:template'));
            })();
        });
        const loadComponentUrl = () => {
            const url = this.get('component_url');
            const hadUrl = this._urlComponent != null;
            this._urlComponent = null;
            if (!url) {
                if (hadUrl) this.trigger('change:component');
                return;
            }
            fetch(url)
                .then(r => (r.ok ? r.text() : Promise.reject(new Error(`Failed to fetch ${url}: ${r.status}`))))
                .then((text) => {
                    if (this.get('component_url') === url) {
                        this._urlComponent = text;
                        this.trigger('change:component');
                    }
                })
                .catch(logFetchError);
        };
        this.on('change:component_url', loadComponentUrl);
        loadComponentUrl();
    }
}

VueComponentModel.serializers = {
    ...DOMWidgetModel.serializers,
};
