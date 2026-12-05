from nicegui import binding, ui

@binding.bindable_dataclass
class Demo:
    number: int = 1

demo = Demo()

@ui.page('/')
def page():
    ui.slider(min=1, max=3).bind_value(demo, 'number')

ui.run()