from ipyvue.Template import Template
from ipyvue.VueComponentRegistry import VueComponent


def test_template_and_component_url_traits():
    t = Template(template_url="/static/example.vue")
    assert t.template is None and t.template_url == "/static/example.vue"
    t.close()

    c = VueComponent(name="url-comp", component=None, component_url="/static/comp.vue")
    assert c.component is None and c.component_url == "/static/comp.vue"
    c.close()
