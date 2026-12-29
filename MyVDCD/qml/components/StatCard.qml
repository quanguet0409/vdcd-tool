import QtQuick
import "../styles"

Rectangle {
    id: root
    property string title: ""
    property string value: "—"
    property string sub: ""
    property string glyph: "●"
    property color accent: Theme.primary

    radius: 14
    color: Theme.surf
    border.width: 1
    border.color: mouse.containsMouse ? Qt.rgba(0.31, 0.55, 1.0, 0.55) : Theme.border
    Behavior on border.color { ColorAnimation { duration: 150 } }
    implicitHeight: 112

    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true }

    Rectangle {
        width: 40; height: 40; radius: 12
        anchors.left: parent.left
        anchors.leftMargin: 16
        anchors.top: parent.top
        anchors.topMargin: 16
        color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.16)
        Text {
            anchors.centerIn: parent
            text: root.glyph
            color: root.accent
            font.pixelSize: Theme.fs(18)
        }
    }
    Text {
        anchors.left: parent.left
        anchors.leftMargin: 16
        anchors.top: parent.top
        anchors.topMargin: 66
        text: root.value
        color: Theme.txt
        font.family: "Segoe UI"
        font.pixelSize: Theme.fs(26)
        font.weight: Font.DemiBold
    }
    Text {
        anchors.right: parent.right
        anchors.rightMargin: 16
        anchors.top: parent.top
        anchors.topMargin: 78
        text: root.title
        color: Theme.txt2
        font.family: "Segoe UI"
        font.pixelSize: Theme.fs(12)
    }
    Text {
        visible: root.sub.length > 0
        anchors.left: parent.left
        anchors.leftMargin: 16
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
        text: root.sub
        color: Theme.txt2
        font.pixelSize: Theme.fs(11)
    }
}
