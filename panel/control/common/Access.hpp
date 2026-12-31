#pragma once
// Each result is a snapshot of this process. No persistence, no request or retry side effects.
namespace keyboard_access {
struct State {
    bool post;
    bool focus;
    bool secure;
    constexpr bool canType() const { return post && !secure; }
    constexpr bool supportsAutomatic() const { return post && focus; }
    constexpr bool canDetect() const { return supportsAutomatic() && !secure; }
};
}
