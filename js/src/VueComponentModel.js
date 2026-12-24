/* eslint camelcase: off */
import { DOMWidgetModel } from '@jupyter-widgets/base';
import {TemplateModel} from './Template';
import { VueTemplateModel } from './VueTemplateModel';
import { jupyterWidgetComponent } from './VueTemplateRenderer';
import {getAsyncComponent} from "./esmVueTemplate";
import { version } from './version';
import { fetchText, logFetchError } from './urlFetch';

const apps = new Set();
const appsWithBaseComponents = new WeakSet();
const registeredComponentsByApp = new WeakMap();
const modulePlugins = new Map();

export function addApp(app, widget_manager) {
    apps.add(app);

    if (!appsWithBaseComponents.has(app)) {
        app.component('jupyter-widget', jupyterWidgetComponent());
        appsWithBaseComponents.add(app);
    }
    modulePlugins.forEach(plugin => app.use(plugin));

    return syncComponentModels(app, widget_manager);
}

/* An ES module (see esm.py) whose default export is a vue plugin registers
 * its own components: we app.use it on every app, current and future.
 * app.use ignores repeated installs of the same plugin. Returns the names of
 * the components the plugin (re)registered. */
export function installModulePlugin(moduleName, plugin) {
    modulePlugins.set(moduleName, plugin);
    const componentNames = new Set();
    apps.forEach((app) => {
        const before = { ...app._context.components };
        app.use(plugin);
        Object.entries(app._context.components)
            .filter(([name, component]) => before[name] !== component)
            .forEach(([name]) => componentNames.add(name));
    });
    return [...componentNames];
}

function kebabCase(name) {
    return name.replace(/([a-z0-9])([A-Z])/g, '$1-$2').toLowerCase();
}

function pascalCase(name) {
    return name.split('-').map(part => part.charAt(0).toUpperCase() + part.slice(1)).join('');
}

/* Vue resolves a tag in kebab or Pascal case, whichever way it was registered. */
export function usesTag(template, name) {
    const names = [...new Set([name, kebabCase(name), pascalCase(name)])].join('|');
    return typeof template === 'string' && new RegExp(`<(${names})[\\s/>]`).test(template);
}

/* Re-renders every template that isAffected(model, templateModel) selects,
 * through the same change:template path as a template hot reload. */
export async function refreshTemplates(widget_manager, isAffected) {
    const models = await Promise.all(Object.values(widget_manager._models));
    new Set(models
        .filter(model => model instanceof VueTemplateModel)
        .map(model => [model, model.get('template') instanceof TemplateModel ? model.get('template') : model])
        .filter(([model, templateModel]) => isAffected(model, templateModel))
        .map(([, templateModel]) => templateModel))
        .forEach(templateModel => templateModel.trigger('change:template'));
}

async function syncComponentModels(app, widget_manager) {
    const models = await Promise.all(Object.values(widget_manager._models));
    models
        .filter(model => model instanceof VueComponentModel)
        .forEach(model => registerComponentModel(app, model))
}

export function removeApp(app) {
    apps.delete(app);
}

function registerComponentModel(app, model) {
    let registeredComponents = registeredComponentsByApp.get(app);
    if (!registeredComponents) {
        registeredComponents = new Map();
        registeredComponentsByApp.set(app, registeredComponents);
    }

    if (registeredComponents.get(model.model_id) === model.compiledComponent) {
        return;
    }

    const name = model.get('name');
    app.component(name, model.compiledComponent);
    registeredComponents.set(model.model_id, model.compiledComponent);
}

export class VueComponentModel extends DOMWidgetModel {
    defaults() {
        return {
            ...super.defaults(),
            ...{
                _model_name: 'VueComponentModel',
                _model_module: 'jupyter-vue',
                _model_module_version: version,
                name: null,
                component: null,
                component_url: null,
                source_url: null,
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

        /* With only component_url there is no source yet. Pass a pending
         * promise into defineAsyncComponent so Vue mounts it in place when
         * the first fetch ends, without rebuilding templates that use it. */
        let resolveSource = null;
        let pendingSource = !this.get('component') && this.get('component_url')
            ? new Promise((resolve) => { resolveSource = resolve; }) : null;

        const compileComponent = () => {
            this.compiledComponent = getAsyncComponent(pendingSource || this.getComponent(), {}, {
                styleOwnerKey: `component-${this.model_id}`,
                sourceURL: this.get('source_url') || `ipyvue-component-${this.model_id}.vue`,
            });
        };

        const refreshAffectedTemplates = async () => {
            const models = await Promise.all(Object.values(widget_manager._models));
            const componentModels = models
                .filter(model => model instanceof VueComponentModel);

            const affectedComponents = [];

            function find_usage(searchName) {
                affectedComponents.push(searchName);
                componentModels
                    .filter(model => usesTag(model.getComponent(), searchName))
                    .forEach((model) => {
                        const cname = model.get('name');
                        if (!affectedComponents.includes(cname)) {
                            find_usage(cname);
                        }
                    });
            }

            find_usage(name);

            refreshTemplates(widget_manager, (model, templateModel) => affectedComponents
                .some(cname => usesTag(
                    templateModel.getTemplate ? templateModel.getTemplate() : templateModel.get('template'),
                    cname,
                )));
        };

        compileComponent();

        apps.forEach(app => registerComponentModel(app, this));
        if (pendingSource) {
            /* refresh templates (and nested SFCs) that rendered this tag before registration */
            refreshAffectedTemplates();
        }
        this.on('change:component', () => {
            if (pendingSource) {
                /* first source: the pending async component takes it in place */
                resolveSource(this.getComponent());
                pendingSource = null;
                return;
            }
            compileComponent();
            apps.forEach(app => registerComponentModel(app, this));
            refreshAffectedTemplates();
        });
        this.on('change:source_url', () => {
            compileComponent();
            apps.forEach(app => registerComponentModel(app, this));
        });
        /* Fetch component_url into _urlComponent instead of the synced
         * `component` trait. trigger('change:component') is a local Backbone
         * event only (does not call save_changes() or message the backend); it
         * recompiles the Vue component and refreshes templates that use it. */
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
