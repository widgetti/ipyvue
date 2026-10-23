/* A child widget renders inline in its parent's Vue tree, so its Vue
 * component can outlive its model: after the kernel closed the model, a
 * watcher or v-model write would throw 'Syncing error: no comm channel
 * defined'. The kernel can not receive the change, so we drop it. */
export function saveChanges(model, callbacks) {
    if (model.comm === undefined) {
        console.debug(`ipyvue: not syncing closed model ${model.model_id}`);
        return;
    }
    model.save_changes(callbacks);
}
