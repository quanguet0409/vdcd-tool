import QtQuick
import QtQuick.Layouts
import "../styles"

Rectangle {
    id: root
    property int currentIndex: 0
    property var items: [
        { label: "Overview",   glyph: "◈" },
        { label: "Accounts",   glyph: "☰" },
        { label: "Attendance", glyph: "◉" },
        { label: "Console",    glyph: "▤" },
        { label: "Automation", glyph: "⇅" },
        { label: "Settings",   glyph: "⚙" }
    ]
    signal selected(int index)

    color: Theme.sidebar
    border.color: Theme.border
    border.width: 0

    // logo + brand
    ColumnLayout {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 18
        spacing: 2
        RowLayout {
            spacing: 10
            Rectangle {
                width: 34; height: 34; radius: 10
                color: Theme.primary
                Text { anchors.centerIn: parent; text: "M"; color: "#fff"; font.family: "Segoe UI"; font.pixelSize: Theme.fs(18); font.weight: Font.Bold }
            }
            ColumnLayout {
                spacing: 0
                Text { text: "MyVDCD"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(17); font.weight: Font.DemiBold }
                Text { text: "2.0 · ATTENDANCE"; color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(9); font.weight: Font.Medium }
            }
            Item { Layout.fillWidth: true }
        }
    }

    // nav
    ColumnLayout {
        anchors.top: parent.top
        anchors.topMargin: 90
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        spacing: 4

        Repeater {
            model: root.items
            delegate: Rectangle {
                id: navItem
                required property int index
                required property var modelData
                Layout.fillWidth: true
                height: 42
                radius: 10
                color: root.currentIndex === index ? Qt.rgba(0.31, 0.55, 1.0, 0.14) : (navMa.containsMouse ? Theme.elev : "transparent")
                Behavior on color { ColorAnimation { duration: 150 } }

                Rectangle {
                    width: 3
                    height: 20
                    radius: 2
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    color: Theme.primary
                    opacity: root.currentIndex === index ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 180 } }
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    spacing: 10
                    Text { text: modelData.glyph; color: root.currentIndex === index ? Theme.primary : Theme.txt2; font.pixelSize: Theme.fs(14) }
                    Text {
                        text: modelData.label
                        color: root.currentIndex === index ? Theme.txt : Theme.txt2
                        font.family: "Segoe UI"
                        font.pixelSize: Theme.fs(13)
                        font.weight: root.currentIndex === index ? Font.DemiBold : Font.Normal
                    }
                    Item { Layout.fillWidth: true }
                }
                MouseArea {
                    id: navMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.selected(index)
                }
            }
        }
    }

    // footer
    Column {
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.leftMargin: 18
        anchors.bottomMargin: 14
        spacing: 2
        Text { text: "v2.0.0"; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
        Text { text: "MyVDCD Auto Attendance"; color: Theme.border; font.pixelSize: Theme.fs(9); font.family: "Segoe UI" }
    }
}
