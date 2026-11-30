/* Sysible Lock Screen — make the lock screen look like the wallpaper it is
 * already showing.
 *
 * THE PROBLEM, MEASURED. gnome-shell 43 builds the unlock dialog's background
 * with a BackgroundManager that is given no settingsSchema, so it falls back to
 * org.gnome.desktop.background — the desktop wallpaper, already the right image.
 * It then applies a BlurEffect at sigma 60 and brightness 0.55
 * (js/ui/unlockDialog.js). A 60-pixel blur erases line art, and line art is what
 * the Sysible wallpapers are. Applying the shell's real treatment to the shipped
 * files: every dark style lands at a mean luminance of 7-15 out of 255 and a
 * detail spread (standard deviation) of 1.5-2.6, against 11.7 for the unblurred
 * wallpaper. The light styles do not escape it either -- they come out as a flat
 * grey at sd 2.5. At sigma 60 NO wallpaper is recognisable, which is what was
 * reported: "the workstation lock page doesn't mirror the currently selected
 * wallpaper".
 *
 * WHY THE BLUR AND NOT THE BRIGHTNESS. Raising brightness alone to 1.0 moves the
 * mean to 13.8 and the detail spread only to 2.6 -- a lighter flat field, still
 * nothing to recognise. The blur is what destroys the linework, so the blur is
 * what has to come down. At sigma 10 / brightness 0.95 the spread is 5.1 and the
 * contours and the wordmark read, while staying dark enough behind the clock for
 * white text.
 *
 * WHY AN EXTENSION AND NOT THE SHELL'S OWN THEME. The other way to reach this is
 * gnome-shell-theme.gresource, and that file sits directly in the boot-to-greeter
 * path: a bad rebuild renders fine on most GPUs and wedges the GDM greeter on
 * some, costing a desktop rather than a logo. That is why 547444b took the old
 * rebuild out. An extension runs in the user session, after login, and cannot
 * stop a greeter coming up. If it is disabled -- including by GNOME's own
 * disable-user-extensions kill switch -- the lock screen simply goes back to the
 * stock blur. Nothing breaks.
 *
 * Targets GNOME Shell 43/44 (Debian bookworm), legacy imports. */
const { St } = imports.gi;
const UnlockDialog = imports.ui.unlockDialog.UnlockDialog;

// gnome-shell's own values are 60 / 0.55. See the measurements above.
const SIGMA = 10;
const BRIGHTNESS = 0.95;

let _original = null;

function init() {}

function enable() {
    // Only patch what is actually there. If a GNOME upgrade renames or drops
    // this method, do nothing rather than install an override that the shell
    // will never call and that disable() would then restore as undefined.
    if (_original || typeof UnlockDialog.prototype._updateBackgroundEffects !== 'function')
        return;

    _original = UnlockDialog.prototype._updateBackgroundEffects;
    UnlockDialog.prototype._updateBackgroundEffects = function () {
        const themeContext = St.ThemeContext.get_for_stage(global.stage);
        for (const widget of this._backgroundGroup) {
            const effect = widget.get_effect('blur');
            if (!effect)
                continue;
            // sigma is scaled by the UI scale factor, exactly as the shell does.
            effect.set({
                brightness: BRIGHTNESS,
                sigma: SIGMA * themeContext.scale_factor,
            });
        }
    };
}

function disable() {
    if (!_original)
        return;
    UnlockDialog.prototype._updateBackgroundEffects = _original;
    _original = null;
}
