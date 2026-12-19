"""Calculator: a touch-friendly calculator for Android (and desktop), built with Kivy.

Features
  * big rounded buttons, live result preview while you type
  * history (saved between launches), tap an entry to reuse its result
  * scientific panel: sin cos tan ln log √ π ^ x², DEG/RAD switch
  * three themes (Slate, Cherry, Light), copy result, vibration on keypress
  * long-press DEL to clear everything, missing brackets are closed for you
"""

import json
import os
import re

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.utils import get_color_from_hex, platform

from logic import calculate, close_brackets

# --------------------------------------------------------------------------
# Look and feel
# --------------------------------------------------------------------------


def _theme(bg, screen, text, subtext, accent, number, function, operator, equals):
    """Build a theme. Button colours are (normal, pressed, text) as hex strings."""

    def convert(value):
        if isinstance(value, tuple):
            return tuple(get_color_from_hex(item) for item in value)
        return get_color_from_hex(value)

    return {
        "bg": convert(bg), "screen": convert(screen), "text": convert(text),
        "subtext": convert(subtext), "accent": convert(accent),
        "number": convert(number), "function": convert(function),
        "operator": convert(operator), "equals": convert(equals),
    }


THEMES = {
    # Matches the app icon
    "slate": _theme(
        bg="#171a2b", screen="#0f1220", text="#f4f4f8", subtext="#8d92b0", accent="#ff9500",
        number=("#4b4e66", "#666a88", "#ffffff"),
        function=("#32354d", "#494d6c", "#d7dbf5"),
        operator=("#5c607d", "#767a9c", "#ffffff"),
        equals=("#ff8a00", "#ffa63d", "#ffffff"),
    ),
    # The colours of the original desktop version
    "cherry": _theme(
        bg="#1d1029", screen="#2b203b", text="#ffffff", subtext="#a58fbd", accent="#ff75a5",
        number=("#40354e", "#564868", "#ffffff"),
        function=("#232e52", "#34436f", "#c9d6ff"),
        operator=("#642747", "#85365f", "#ffb3cc"),
        equals=("#e0558a", "#ff75a5", "#ffffff"),
    ),
    "light": _theme(
        bg="#f4f1f7", screen="#ffffff", text="#241f2e", subtext="#7b7488", accent="#e0558a",
        number=("#ffffff", "#e6e0ee", "#241f2e"),
        function=("#e3dcee", "#cfc5df", "#4a3b66"),
        operator=("#ffd2e1", "#ffb3cc", "#8a1f4d"),
        equals=("#e0558a", "#ff75a5", "#ffffff"),
    ),
}
THEME_ORDER = ["slate", "cherry", "light"]

# Rows of the main keypad: (label, colour group)
KEYPAD = [
    [("AC", "function"), ("DEL", "function"), ("%", "function"), ("÷", "operator")],
    [("7", "number"), ("8", "number"), ("9", "number"), ("×", "operator")],
    [("4", "number"), ("5", "number"), ("6", "number"), ("−", "operator")],
    [("1", "number"), ("2", "number"), ("3", "number"), ("+", "operator")],
    [("(", "function"), (")", "function"), ("0", "number"), (".", "number")],
]
SCIENTIFIC = [
    ["DEG", "sin", "cos", "tan", "π"],
    ["√", "ln", "log", "^", "x²"],
]
# What a scientific button types into the expression
INSERTS = {"sin": "sin(", "cos": "cos(", "tan": "tan(", "ln": "ln(",
           "log": "log(", "√": "√(", "x²": "^2"}
FUNCTION_TOKENS = ("sin(", "cos(", "tan(", "ln(", "log(", "√(")

OPERATORS = "+−×÷^"
MAX_HISTORY = 50

# Keys typed on a physical keyboard
KEYBOARD = {"*": "×", "/": "÷", "-": "−", "x": "×", "=": "=", "^": "^",
            "+": "+", "%": "%", "(": "(", ")": ")", ".": ".", ",": "."}


# --------------------------------------------------------------------------
# Saved settings and history
# --------------------------------------------------------------------------


class Store:
    """Keeps history and settings in a small JSON file."""

    def __init__(self, path):
        self.path = path
        self.data = {"history": [], "theme": "slate", "degrees": True,
                     "scientific": False, "vibrate": True}
        try:
            with open(path, encoding="utf-8") as file:
                saved = json.load(file)
            if isinstance(saved, dict):
                self.data.update(saved)
        except (OSError, ValueError):
            pass
        if self.data["theme"] not in THEMES:
            self.data["theme"] = "slate"
        if not isinstance(self.data["history"], list):
            self.data["history"] = []

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as file:
                json.dump(self.data, file, ensure_ascii=False)
        except OSError:
            pass  # not being able to save is not worth crashing for


# --------------------------------------------------------------------------
# Small widgets
# --------------------------------------------------------------------------


class Panel(BoxLayout):
    """A box with a rounded, coloured background."""

    def __init__(self, radius=24, **kwargs):
        super().__init__(**kwargs)
        self.radius = dp(radius)
        with self.canvas.before:
            self._color = Color(0, 0, 0, 1)
            self._shape = RoundedRectangle()
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_):
        self._shape.pos = self.pos
        self._shape.size = self.size
        self._shape.radius = [self.radius]

    def set_color(self, rgba):
        self._color.rgba = rgba


class StyledButton(ButtonBehavior, Label):
    """A rounded button that changes colour while pressed."""

    def __init__(self, text, group, scale=0.34, **kwargs):
        super().__init__(text=text, bold=True, **kwargs)
        self.key = text
        self.group = group
        self.scale = scale
        self.palette = None
        with self.canvas.before:
            self._color = Color(0, 0, 0, 1)
            self._shape = RoundedRectangle()
        self.bind(pos=self._sync, size=self._sync, state=self._paint)

    def _sync(self, *_):
        self._shape.pos = self.pos
        self._shape.size = self.size
        self._shape.radius = [min(self.width, self.height) * 0.4]
        if self.scale:  # scale=0 means "I set the font size myself"
            self.font_size = self.height * self.scale

    def apply_theme(self, theme):
        self.palette = theme[self.group]
        self._paint()

    def _paint(self, *_):
        if self.palette:
            normal, pressed, text = self.palette
            self._color.rgba = pressed if self.state == "down" else normal
            self.color = text


def make_label(**kwargs):
    """A label whose text is aligned inside its own box."""
    label = Label(**kwargs)
    label.bind(size=lambda widget, size: setattr(widget, "text_size", size))
    return label


# --------------------------------------------------------------------------
# The calculator screen
# --------------------------------------------------------------------------


class Calculator(BoxLayout):
    def __init__(self, store, **kwargs):
        super().__init__(orientation="vertical", padding=dp(14),
                         spacing=dp(10), **kwargs)
        self.store = store
        self.expression = ""
        self.message = ""        # "Error" and similar
        self.sub_text = ""       # the line above the big number after pressing =
        self.showing_result = False
        self.degrees = bool(store.data["degrees"])
        self.theme_name = store.data["theme"]
        self.buttons = []
        self.hold_event = None
        self.vibrator = None

        self.build_top_bar()
        self.build_display()
        self.build_scientific_panel()
        self.build_keypad()

        self.set_scientific(bool(store.data["scientific"]))
        self.apply_theme()
        self.refresh()
        Window.bind(on_textinput=self.on_textinput, on_key_down=self.on_key_down)

    # ---- building the screen ------------------------------------------

    def add_button(self, text, group, scale=0.34, **kwargs):
        button = StyledButton(text, group, scale=scale, **kwargs)
        button.bind(on_press=self.on_button_press, on_release=self.on_button_release)
        self.buttons.append(button)
        return button

    def build_top_bar(self):
        bar = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        self.title_label = make_label(text="Calculator", bold=True, font_size=sp(17),
                                      halign="left", valign="middle")
        bar.add_widget(self.title_label)
        widths = {"Copy": 54, "History": 66, "Theme": 58, "SCI": 46}
        for name, action in (("Copy", self.copy_result), ("History", self.show_history),
                             ("Theme", self.next_theme), ("SCI", self.toggle_scientific)):
            button = StyledButton(name, "function", scale=0.3, size_hint_x=None,
                                  width=dp(widths[name]))
            button.bind(on_release=lambda _b, run=action: run())
            self.buttons.append(button)
            bar.add_widget(button)
        self.add_widget(bar)

    def build_display(self):
        self.display = Panel(orientation="vertical", size_hint_y=0.25,
                             padding=(dp(18), dp(10)))
        self.sub_label = make_label(halign="right", valign="middle",
                                    size_hint_y=0.32, font_size=sp(18),
                                    shorten=True, shorten_from="left")
        self.main_label = make_label(halign="right", valign="middle", bold=True,
                                     size_hint_y=0.68, shorten=True,
                                     shorten_from="left")
        self.main_label.bind(size=lambda *_: self.fit_font())
        self.display.add_widget(self.sub_label)
        self.display.add_widget(self.main_label)
        self.add_widget(self.display)

    def build_scientific_panel(self):
        self.sci_panel = GridLayout(cols=5, spacing=dp(8), size_hint_y=None,
                                    height=dp(116))
        for row in SCIENTIFIC:
            for label in row:
                self.sci_panel.add_widget(self.add_button(label, "function", scale=0.38))
        self.deg_button = next(b for b in self.buttons if b.key == "DEG")
        self.add_widget(self.sci_panel)

    def build_keypad(self):
        pad = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_y=0.75)
        for row in KEYPAD:
            line = BoxLayout(spacing=dp(10))
            for label, group in row:
                line.add_widget(self.add_button(label, group))
            pad.add_widget(line)
        pad.add_widget(self.add_button("=", "equals", scale=0.4))
        self.add_widget(pad)

    # ---- themes and layout ----------------------------------------------

    @property
    def theme(self):
        return THEMES[self.theme_name]

    def apply_theme(self):
        theme = self.theme
        Window.clearcolor = theme["bg"]
        self.display.set_color(theme["screen"])
        self.main_label.color = theme["text"]
        self.sub_label.color = theme["subtext"]
        self.title_label.color = theme["accent"]
        for button in self.buttons:
            button.apply_theme(theme)

    def next_theme(self):
        index = THEME_ORDER.index(self.theme_name)
        self.theme_name = THEME_ORDER[(index + 1) % len(THEME_ORDER)]
        self.store.data["theme"] = self.theme_name
        self.store.save()
        self.apply_theme()

    def set_scientific(self, visible):
        self.store.data["scientific"] = visible
        self.sci_panel.opacity = 1 if visible else 0
        self.sci_panel.disabled = not visible
        self.sci_panel.height = dp(116) if visible else 0
        self.deg_button.text = "DEG" if self.degrees else "RAD"

    def toggle_scientific(self):
        self.set_scientific(not self.store.data["scientific"])
        self.store.save()

    def fit_font(self):
        """Shrink the big number so long expressions still fit."""
        text = self.main_label.text or "0"
        size = min(self.main_label.height * 0.85, sp(60))
        needed = len(text) * size * 0.56
        available = max(self.main_label.width, 1)
        if needed > available:
            size = max(available / (len(text) * 0.56), sp(24))
        self.main_label.font_size = size

    def refresh(self):
        self.main_label.text = self.message or self.expression or "0"
        self.sub_label.text = self.sub_text if self.showing_result else self.preview()
        self.fit_font()

    # ---- live preview -----------------------------------------------------

    def preview_value(self):
        """The answer so far, or '' if the expression isn't finished yet."""
        if not self.expression or self.showing_result:
            return ""
        try:
            value = calculate(self.expression, self.degrees).replace("-", "−")
        except (ArithmeticError, ValueError, SyntaxError, RecursionError):
            return ""
        return "" if value == close_brackets(self.expression) else value

    def preview(self):
        value = self.preview_value()
        return f"= {value}" if value else ""

    # ---- pressing buttons ---------------------------------------------------

    def on_button_press(self, button):
        self.haptic()
        self.press(button.key)
        if button.key == "DEL":  # holding DEL clears everything
            self.cancel_hold()
            self.hold_event = Clock.schedule_once(lambda _dt: self.press("AC"), 0.6)

    def on_button_release(self, _button):
        self.cancel_hold()

    def cancel_hold(self):
        if self.hold_event:
            self.hold_event.cancel()
            self.hold_event = None

    def press(self, key):
        self.message = ""
        if key == "AC":
            self.expression = ""
            self.sub_text = ""
            self.showing_result = False
        elif key == "DEL":
            self.delete()
        elif key == "=":
            self.equals()
            return
        elif key in ("DEG", "RAD"):
            self.degrees = not self.degrees
            self.store.data["degrees"] = self.degrees
            self.store.save()
            self.deg_button.text = "DEG" if self.degrees else "RAD"
        else:
            self.insert(INSERTS.get(key, key))
        self.refresh()

    def delete(self):
        if self.showing_result:
            self.expression = ""
            self.showing_result = False
            return
        for token in FUNCTION_TOKENS:
            if self.expression.endswith(token):
                self.expression = self.expression[:-len(token)]
                return
        self.expression = self.expression[:-1]

    def insert(self, text):
        starts_new = text[0].isdigit() or text[0] in ".(π√" or text in FUNCTION_TOKENS
        if self.showing_result:
            # A number after a result starts over; an operator carries on from it
            if starts_new:
                self.expression = ""
            self.showing_result = False
        expression = self.expression
        last = expression[-1:]

        if text in OPERATORS:
            if not expression or last == "(":
                if text != "−":
                    return
            elif last in OPERATORS:
                if text == "−" and last in "×÷^":
                    pass  # allow 5×−2
                else:
                    expression = expression.rstrip(OPERATORS)
                    if not expression and text != "−":
                        return
        elif text == "^2":
            if not expression or last in OPERATORS + "(":
                return
        elif text == ".":
            current = re.search(r"[\d.]*$", expression).group()
            if "." in current:
                return
            if not current:
                text = "0."
        elif text.isdigit():
            if re.search(r"(?<![\d.])0$", expression):  # 0 then 5 -> 5, not 05
                expression = expression[:-1]
        elif text == ")":
            if expression.count("(") <= expression.count(")") or last in OPERATORS + "(":
                return
        elif text == "%":
            if not (last.isdigit() or last in ").π"):
                return

        self.expression = expression + text

    def equals(self):
        if not self.expression:
            return
        try:
            result = calculate(self.expression, self.degrees).replace("-", "−")
        except ZeroDivisionError:
            return self.show_error("Can't divide by 0")
        except (ArithmeticError, ValueError, SyntaxError, RecursionError):
            return self.show_error("Error")
        full = close_brackets(self.expression)
        self.sub_text = f"{full} ="
        if full != result:
            self.add_history(full, result)
        self.expression = result
        self.showing_result = True
        self.refresh()

    def show_error(self, message):
        self.expression = ""
        self.sub_text = ""
        self.showing_result = False
        self.message = message
        self.refresh()

    # ---- keyboard (tablets, Chromebooks, desktop) -------------------------

    def on_textinput(self, _window, text):
        key = KEYBOARD.get(text, text)
        if (len(key) == 1 and key in "0123456789") or key in KEYBOARD.values():
            self.press(key)

    def on_key_down(self, _window, key, _scancode, _text, _modifiers):
        if key in (13, 271):    # Enter
            self.press("=")
            return True
        if key == 8:            # Backspace
            self.press("DEL")
            return True
        if key == 127:          # Delete
            self.press("AC")
            return True
        return False

    # ---- extras ---------------------------------------------------------------

    def haptic(self):
        """A tiny buzz on each key press (Android only)."""
        if platform != "android" or not self.store.data["vibrate"]:
            return
        try:
            if self.vibrator is None:
                from jnius import autoclass
                activity = autoclass("org.kivy.android.PythonActivity").mActivity
                context = autoclass("android.content.Context")
                self.vibrator = activity.getSystemService(context.VIBRATOR_SERVICE)
            self.vibrator.vibrate(12)
        except Exception:  # vibration is optional, never let it break typing
            self.store.data["vibrate"] = False

    def copy_result(self):
        value = self.expression if self.showing_result else (self.preview_value() or self.expression)
        Clipboard.copy((value or "0").replace("−", "-"))
        self.sub_label.text = "Copied"
        Clock.schedule_once(lambda _dt: self.refresh(), 1.2)

    def add_history(self, expression, result):
        history = self.store.data["history"]
        entry = [expression, result]
        if history and history[0] == entry:
            return
        history.insert(0, entry)
        del history[MAX_HISTORY:]
        self.store.save()

    def use_result(self, result):
        self.message = ""
        self.expression = result
        self.sub_text = ""
        self.showing_result = True
        self.refresh()

    def show_history(self):
        theme = self.theme
        popup = ModalView(size_hint=(0.92, 0.82), background="",
                          background_color=theme["bg"])
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))

        header = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        heading = make_label(text="History", bold=True, font_size=sp(20),
                             halign="left", valign="middle", color=theme["accent"])
        vibrate = StyledButton("", "function", scale=0.36, size_hint_x=None, width=dp(116))
        clear = StyledButton("Clear", "operator", scale=0.36, size_hint_x=None, width=dp(64))

        def label_vibrate():
            vibrate.text = "Buzz: " + ("On" if self.store.data["vibrate"] else "Off")

        def toggle_vibrate(_b):
            self.store.data["vibrate"] = not self.store.data["vibrate"]
            self.store.save()
            label_vibrate()

        def clear_history(_b):
            self.store.data["history"].clear()
            self.store.save()
            popup.dismiss()

        label_vibrate()
        vibrate.bind(on_release=toggle_vibrate)
        clear.bind(on_release=clear_history)
        for widget in (vibrate, clear):
            widget.apply_theme(theme)
        for widget in (heading, vibrate, clear):
            header.add_widget(widget)
        box.add_widget(header)

        history = self.store.data["history"]
        if not history:
            box.add_widget(Label(text="No calculations yet", color=theme["subtext"]))
        else:
            rows = GridLayout(cols=1, spacing=dp(8), size_hint_y=None)
            rows.bind(minimum_height=rows.setter("height"))
            for expression, result in history:
                shown = expression if len(expression) <= 30 else "…" + expression[-29:]
                row = StyledButton(f"{shown}\n= {result}", "number", scale=0.0,
                                   size_hint_y=None, height=dp(66))
                row.font_size = sp(17)
                row.bind(size=lambda w, s: setattr(w, "text_size", (s[0] - dp(24), s[1])))
                row.halign = "left"
                row.valign = "middle"
                row.apply_theme(theme)
                row.bind(on_release=lambda _b, r=result: (popup.dismiss(), self.use_result(r)))
                rows.add_widget(row)
            scroll = ScrollView(bar_width=dp(4))
            scroll.add_widget(rows)
            box.add_widget(scroll)

        popup.add_widget(box)
        popup.open()


# --------------------------------------------------------------------------
# The app
# --------------------------------------------------------------------------


class CalculatorApp(App):
    title = "Calculator"
    icon = os.path.join("assets", "icon.png")

    def build(self):
        self.store = Store(os.path.join(self.user_data_dir, "state.json"))
        return Calculator(self.store)

    def on_pause(self):
        self.store.save()
        return True  # lets Android pause the app instead of closing it

    def on_stop(self):
        self.store.save()


if __name__ == "__main__":
    CalculatorApp().run()
