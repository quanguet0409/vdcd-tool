import QtQuick
import "../styles"

Rectangle {
    id: root
    property string message: ""
    property string kind: "info"
    property var accent: kind === "success" ? Theme.success
                        : kind === "error" ? Theme.danger
                        : kind === "warn" ? Theme.warning : Theme.primary

    radius: 12
    color: Theme.elev
    border.width: 1
    border.color: accent
    implicitWidth: Math.min(420, label.implicitWidth + 44)
    implicitHeight: 46

    Rectangle { width: 4; height: parent.height - 16; radius: 2; anchors.verticalCenter: parent.verticalCenter; anchors.left: parent.left; anchors.leftMargin: 8; color: root.accent }
    Text {
        id: label
        anchors.centerIn: parent
        text: root.message
        color: Theme.txt
        font.family: "Segoe UI"
        font.pixelSize: Theme.fs(13)
        elide: Text.ElideRight
    }
}
