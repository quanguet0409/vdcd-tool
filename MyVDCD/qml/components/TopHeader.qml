import QtQuick
import QtQuick.Layouts
import "../styles"

Rectangle {
    id: root
    property string title: "Overview"
    property bool online: false
    color: Theme.bg

    height: 62
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.border }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 22
        anchors.rightMargin: 22
        spacing: 10

        ColumnLayout {
            spacing: 0
            Text { text: root.title; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(20); font.weight: Font.DemiBold }
            Text { text: "MyVDCD / " + root.title.toLowerCase(); color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
        }
        Item { Layout.fillWidth: true }

        RowLayout {
            spacing: 6
            Rectangle {
                width: 8; height: 8; radius: 4
                color: root.online ? Theme.success : Theme.danger
                SequentialAnimation on opacity {
                    running: true; loops: Animation.Infinite
                    NumberAnimation { from: 1; to: 0.35; duration: 900 }
                    NumberAnimation { from: 0.35; to: 1; duration: 900 }
                }
            }
            Text { text: root.online ? "Online" : "Offline"; color: root.online ? Theme.success : Theme.danger; font.pixelSize: Theme.fs(12); font.family: "Segoe UI"; font.weight: Font.DemiBold }
        }

        Rectangle { width: 1; height: 26; color: Theme.border }

        Text {
            id: clockText
            property var now: new Date()
            text: Qt.formatTime(now, "hh:mm:ss") + "  ·  " + Qt.formatDate(now, "dd/MM/yyyy")
            color: Theme.txt
            font.family: "Cascadia Mono"
            font.pixelSize: Theme.fs(12)
            Timer { interval: 1000; running: true; repeat: true; onTriggered: clockText.now = new Date() }
        }
    }
}
