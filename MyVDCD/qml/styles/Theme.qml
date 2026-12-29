pragma Singleton
import QtQuick

QtObject {
    readonly property color bg: "#0B1020"
    readonly property color sidebar: "#10182A"
    readonly property color surf: "#151D30"
    readonly property color elev: "#1B263B"
    readonly property color primary: "#4F8CFF"
    readonly property color primaryHover: "#6BA0FF"
    readonly property color success: "#10B981"
    readonly property color danger: "#EF4444"
    readonly property color warning: "#F59E0B"
    readonly property color txt: "#E8EDF7"
    readonly property color txt2: "#94A3B8"
    readonly property color border: "#26334A"
    readonly property color infoLog: "#60A5FA"
    readonly property color consoleBg: "#070C18"

    property real scale: 1.0
    function fs(px) { return Math.round(px * scale) }
}
