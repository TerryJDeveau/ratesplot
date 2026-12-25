"""The web page's Settings (batch 55): the program's own rules, each with its default and its bounds, in place of the charts.

The help opens as another tab of the browser, at an address of its own, which couldn't change this visit's charts. So the
settings are a view of the same visit: the page shows them where the charts were, the sidebar as it is, with "Back to the
charts"; the charts are drawn then, once, however many rules were changed. A window over the charts (Streamlit's dialog)
was the other way: narrower than the 230 rules want, and closed by a click beside it.

Its rows are made from ``settings.SETTINGS`` and ``settings.FIXED``, as the window's are (``gui_settings``): this module
holds no rule and no figure. The visit's state is ``web``'s: what is in force, what is typed and refused, and the callbacks.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

import streamlit as st

from .settings import (
    ALL_DEFAULTS_LABEL,
    CHOICE,
    FIXED,
    FIXED_HEADING,
    FIXED_INTRO,
    SETTINGS_INTRO,
    SETTINGS_LABEL,
    TEXT,
    by_name,
    groups,
    settings_in,
)

BOX = "setting:"  # + a setting's name: its box
_BOX_PX = 190
_WIDE_BOX_PX = 420  # one that holds words
BACK_LABEL = "Back to the charts"


def _options_as_typed(text: str) -> str:
    """``text`` with each option of the command line in it ("--dimensions") set as code: Streamlit's Markdown makes one long dash of two (seen on the live page, 2026-12-24)."""
    return re.sub(r"--[a-z][\w:=-]*", lambda option: f"`{option[0]}`", text)


def texts_in_force(text: str) -> dict[str, str]:
    """What each setting's box shows under the settings of ``text``: its value, or a blank at its default."""
    changed = dict(settings_in(text))
    return {setting.name: setting.text(changed[setting.name]) if setting.name in changed else "" for members in groups().values() for setting in members}


def show(
    text: str, wrong: Mapping[str, str], more: str, *, settle: Callable[[str], None], to_default: Callable[[str], None],
    reset: Callable[[], None], close: Callable[[], None],
) -> None:
    """Lay the settings out. ``text``: those in force; ``wrong``: why a value typed was refused, by name (its box keeps it); ``more``: the help page's address."""
    st.header(SETTINGS_LABEL)
    row = st.container(horizontal=True, wrap=True, vertical_alignment="center")
    row.button(BACK_LABEL, key="settings:back", on_click=close, type="primary")
    row.button(ALL_DEFAULTS_LABEL, key="settings:reset", on_click=reset, disabled=not (settings_in(text) or wrong))
    row.markdown(f"[More]({more})")
    st.caption(SETTINGS_INTRO)
    shown = texts_in_force(text)
    for title, members in groups().items():
        with st.expander(title, expanded=True):
            for setting in members:
                name = setting.name
                if name not in wrong:
                    st.session_state[BOX + name] = shown[name]
                line = st.container(horizontal=True, wrap=True, vertical_alignment="bottom")
                if setting.kind == CHOICE:
                    # None, the default, whose caption it shows in grey as a blank box shows its default.
                    st.session_state[BOX + name] = shown[name] or None
                    line.selectbox(
                        setting.label, [word for word, _caption in setting.choices], key=BOX + name, index=None, format_func=setting.caption,
                        placeholder=setting.default_caption, width=_WIDE_BOX_PX, on_change=settle, args=(name,),
                    )
                else:
                    line.text_input(
                        f"{setting.label} ({setting.unit})" if setting.unit else setting.label,
                        value=str(st.session_state.get(BOX + name, "")), key=BOX + name, placeholder=setting.default_caption,
                        width=_WIDE_BOX_PX if setting.kind == TEXT else _BOX_PX, on_change=settle, args=(name,),
                    )
                line.button("Default", key=f"default:{name}", on_click=to_default, args=(name,), disabled=not shown[name] and name not in wrong)
                if name in wrong:
                    st.error(wrong[name])
                st.caption(_options_as_typed(setting.about))
    st.subheader(FIXED_HEADING, divider="gray")
    st.caption(FIXED_INTRO)
    for group in FIXED:
        with st.expander(f"{group.title} ({len(group.rules)})"):
            st.caption(group.why)
            rows = "\n".join(f"| :gray[{rule.says}] | :gray[{rule.value_text}] | :gray[`{rule.where}`] |" for rule in group.rules)
            st.markdown(f"| Rule | Value | In the program |\n|---|---|---|\n{rows}")
    st.button(BACK_LABEL, key="settings:back again", on_click=close, type="primary")


def box_setting(name: str) -> object:
    """What is typed in setting ``name``'s box, or chosen in its list; "" for its default."""
    return st.session_state.get(BOX + by_name(name).name) or ""
