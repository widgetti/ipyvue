var fs = require('fs');
var path = require('path');
var version = require('./package.json').version;
const rspack = require('@rspack/core');

const nbextensionPath = path.resolve(__dirname, '..', 'ipyvue', 'nbextension');
const distPath = path.resolve(__dirname, 'dist');

const definePlugin = new rspack.DefinePlugin({
    __VUE_OPTIONS_API__: true,
    __VUE_PROD_DEVTOOLS__: false,
});

/* The source maps are larger than the code, so the Python packages leave them out (see
 * pyproject.toml). The npm package has them in dist/. CI, which builds the packages we publish,
 * sets JUPYTER_VUE_CDN_SOURCE_MAPS: the files then point to the maps of this version on
 * jsDelivr. Other builds point to the local .map files, which match the local code.
 */
const cdnSourceMaps = !!process.env.JUPYTER_VUE_CDN_SOURCE_MAPS;

/* What devtool: 'source-map' does, with the url of the map on jsDelivr. */
const cdnSourceMapPlugin = (namespace) =>
    new rspack.SourceMapDevToolPlugin({
        filename: '[file].map',
        publicPath: `https://cdn.jsdelivr.net/npm/jupyter-vue@${version}/dist/`,
        namespace,
    });

/* index.js and nodeps.js (with their chunks) are built once, in dist/, and copied to the
 * nbextension, so the files in the wheel are the files in the npm package, and the maps on
 * jsDelivr fit them. compareBeforeEmit is off, so a file is copied also when it did not change.
 */
class CopyToNbextension {
    apply(compiler) {
        compiler.hooks.assetEmitted.tap('CopyToNbextension', (file, { content }) => {
            fs.mkdirSync(nbextensionPath, { recursive: true });
            fs.writeFileSync(path.join(nbextensionPath, file), content);
        });
    }
}

/* The vue-sfc chunk (see src/esmVueTemplate.js) gets one file with a stable name, so a
 * host can preload it: Solara adds
 * <script src=".../jupyter-vue/nodeps-vue-sfc.js" data-rspack="jupyter-vue-nodeps:chunk-vue-sfc"
 *         onerror="event.target.remove()">.
 * webpack reuses a tag with that src or data-rspack, also one that already failed, and then
 * waits 120 s for it; onerror removes a failed tag, so webpack adds a new one.
 * The build runs rspack, which names the attribute data-rspack; up to 3.2.1 it ran webpack
 * itself, which names it data-webpack.
 * The vue-sfc-ts chunk (sucrase, see src/sfcCompiler.js) has a stable name in the same way:
 * nodeps-vue-sfc-ts.js and index-vue-sfc-ts.js.
 * index.js and nodeps.js share a folder, so each has its own chunk file name and its
 * own uniqueName (chunk loading global): a chunk must not install into the other runtime.
 * The builds set a static publicPath, which src/publicPath.js replaces. With webpack's
 * 'auto' publicPath, they scan the page's <script> tags at load, which can throw.
 */
const optimization = {
    chunkIds: 'named',
    splitChunks: false,
    // rspack drops the license comments by default; this puts them in [file].LICENSE.txt,
    // as webpack did.
    minimizer: [new rspack.SwcJsMinimizerRspackPlugin({ extractComments: true })],
};

const ignoreWarnings = [
    (warning) =>
        warning.message.includes('Critical dependency') &&
        warning.module?.resource?.includes(
            '@vue/compiler-sfc/dist/compiler-sfc.esm-browser.js'
        ),
];

/* Unlike webpack, rspack only parses AMD modules when this is set. Lodash then sets window._,
 * which legacy templates and widgets such as bqplot-image-gl still rely on.
 */
const amd = {};

function amdBundle({ entry, name, externals }) {
    const uniqueName = `jupyter-vue-${name}`;
    return {
        entry,
        output: {
            filename: `${name}.js`,
            chunkFilename: `${name}-[name].js`,
            uniqueName,
            path: distPath,
            library: { type: 'amd' },
            publicPath: '',
            compareBeforeEmit: false,
        },
        devtool: cdnSourceMaps ? false : 'source-map',
        externals,
        optimization,
        mode: 'production',
        performance: {
            maxEntrypointSize: 1400000,
            maxAssetSize: 1400000
        },
        resolve: {
            alias: {
                vue$: 'vue/dist/vue.esm-bundler.js',
            },
        },
        plugins: [
            definePlugin,
            ...(cdnSourceMaps ? [cdnSourceMapPlugin(uniqueName)] : []),
            new CopyToNbextension(),
        ],
        ignoreWarnings,
        amd,
    };
}

module.exports = [
    {
        entry: './lib/extension.js',
        output: {
            filename: 'extension.js',
            path: nbextensionPath,
            library: { type: 'amd' },
        },
        mode: 'production',
        plugins: [definePlugin],
        ignoreWarnings,
        amd,
    },
    amdBundle({
        entry: './lib/embed.js',
        name: 'index',
        externals: ['@jupyter-widgets/base', 'module'],
    }),
    amdBundle({
        entry: './lib/nodeps.js',
        name: 'nodeps',
        externals: ['@jupyter-widgets/base', 'vue', 'module'],
    }),
];
