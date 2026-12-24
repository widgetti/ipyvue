/* eslint camelcase: off */
import { DOMWidgetModel } from '@jupyter-widgets/base';
import Vue from 'vue';
import httpVueLoader from './httpVueLoader';
import { TemplateModel } from './Template';
import { fetchText, logFetchError } from './urlFetch';

/* the same kebab-case form as Vue's hyphenate */
function toKebab(value) {
    return value.replace(/\B([A-Z])/g, '-$1').toLowerCase();
}

function tagRegex(searchName) {
    const kebab = toKebab(searchName);
    const names = kebab !== searchName.toLowerCase() ? `${searchName}|${kebab}` : searchName;
    return new RegExp(`<(?:${names})(?=[\\s/>])`, 'i');
}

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
        this._urlFetchId = 0;
        this._destroyed = false;
        this.once('destroy', () => { this._destroyed = true; });

        const [, { widget_manager }] = args;

        const name = this.get('name');
        const refreshAffectedTemplates = async () => {
            const models = await Promise.all(Object.values(widget_manager._models));
            const componentModels = models
                .filter(model => model instanceof VueComponentModel);

            const affectedComponents = [];

            function find_usage(searchName) {
                affectedComponents.push(searchName);
                const matcher = tagRegex(searchName);
                componentModels
                    .filter(model => matcher.test(model.getComponent()))
                    .forEach((model) => {
                        const cname = model.get('name');
                        if (!affectedComponents.includes(cname)) {
                            find_usage(cname);
                        }
                    });
            }

            find_usage(name);

            const affectedMatchers = affectedComponents.map(tagRegex);
            const affectedTemplateModels = models
                .filter(model => model instanceof TemplateModel
                    && model.getTemplate()
                    && affectedMatchers.some(matcher => matcher.test(model.getTemplate())));

            affectedTemplateModels.forEach(model => model.trigger('change:template'));
        };

        /* With only component_url there is no source yet. Register an async
         * component that waits for it: Vue mounts it in place when the first
         * fetch ends, so templates using it are not destroyed and rebuilt. */
        let resolveSource = null;
        if (!this.get('component') && this.get('component_url')) {
            const source = new Promise((resolve) => { resolveSource = resolve; });
            Vue.component(name, () => source.then(text => httpVueLoader(text)()));
            /* refresh templates (and nested SFCs) that rendered this tag before registration */
            refreshAffectedTemplates();
        } else {
            Vue.component(name, httpVueLoader(this.getComponent()));
        }
        this.on('change:component', () => {
            if (resolveSource) {
                /* first source: the pending async component takes it in place */
                resolveSource(this.getComponent());
                resolveSource = null;
                return;
            }
            Vue.component(name, httpVueLoader(this.getComponent()));
            refreshAffectedTemplates();
        });

        /* Fetch component_url into _urlComponent instead of the synced
         * `component` trait. trigger('change:component') is a local Backbone
         * event only (does not call save_changes() or message the backend); it
         * re-registers the Vue component and refreshes templates that use it. */
        const loadComponentUrl = () => {
            this._urlFetchId += 1;
            const fetchId = this._urlFetchId;
            const url = this.get('component_url');
            const hadUrl = this._urlComponent != null;
            this._urlComponent = null;
            if (!url) {
                if (hadUrl) this.trigger('change:component');
                return;
            }
            const isStale = () => this._destroyed
                || this._urlFetchId !== fetchId
                || this.get('component_url') !== url;
            fetchText(url, isStale)
                .then((text) => {
                    if (text != null && !isStale()) {
                        this._urlComponent = text;
                        if (!this.get('component')) {
                            this.trigger('change:component');
                        }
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
