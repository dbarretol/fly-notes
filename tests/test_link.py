"""LinkLabel: the footer and "Show N more" link widget."""

from fly_notes.ui.link import LinkLabel


def test_link_runs_its_command_and_underlines_while_hovered(root, cfg):
    clicks = []
    link = LinkLabel(root, cfg, command=lambda: clicks.append(1), bg=cfg.colors.footer_bg)
    try:
        assert link.cget("fg") == cfg.colors.link_color

        link._on_enter()
        assert link.cget("fg") == cfg.colors.link_hover
        assert "underline" in str(link.cget("font"))
        link._on_leave()
        assert link.cget("fg") == cfg.colors.link_color
        assert "underline" not in str(link.cget("font"))

        link._run()
        assert clicks == [1]
        # Not focusable: no keyboard bindings and no focus ring.
        assert not link.bind("<Return>")
        assert int(str(link.cget("highlightthickness"))) == 0
    finally:
        link.destroy()


def test_a_focusable_link_runs_on_return_and_space(root, cfg):
    clicks = []
    link = LinkLabel(
        root, cfg, command=lambda: clicks.append(1), bg=cfg.colors.content_bg, focusable=True
    )
    try:
        assert int(str(link.cget("takefocus"))) == 1
        assert int(str(link.cget("highlightthickness"))) == 1
        assert link.cget("highlightcolor") == cfg.colors.border_focus
        for key in ("<Return>", "<space>"):
            assert isinstance(link.bind(key), str)
            link._run()
        assert clicks == [1, 1]
    finally:
        link.destroy()
