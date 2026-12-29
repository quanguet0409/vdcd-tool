import QtQuick
import "../styles"

Item {
    id: root
    property string text: ""
    property color color: Theme.primary
    property color textColor: "#FFFFFF"
    property bool loading: false
    property int fontSize: 14
    property bool ghost: false
    property int radius: 12
    signal clicked()

    implicitWidth: Math.max(96, label.implicitWidth + 44)
    implicitHeight: Math.max(40, label.implicitHeight + 22)

    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: root.ghost ? (ma.containsMouse ? Theme.elev : "transparent") : (
               !root.enabled ? Qt.rgba(0.35, 0.4, 0.5, 0.35) :
               ma.pressed ? Qt.darker(root.color, 1.22) :
               ma.containsMouse ? Qt.lighter(root.color, 1.14) : root.color)
        border.color: root.ghost ? Theme.border : "transparent"
        border.width: root.ghost ? 1 : 0
        Behavior on color { ColorAnimation { duration: 150 } }

        Row {
            anchors.centerIn: parent
            spacing: 8
            Text {
                visible: root.loading
                text: "◌"
                color: root.textColor
                font.pixelSize: Theme.fs(root.fontSize + 2)
                RotationAnimator on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite; running: root.loading }
            }
            Text {
                id: label
                text: root.text
                color: root.enabled ? root.textColor : Theme.txt2
                font.family: "Segoe UI"
                font.pixelSize: Theme.fs(root.fontSize)
                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }
        }
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        enabled: root.enabled && !root.loading
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
