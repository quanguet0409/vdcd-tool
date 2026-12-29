import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "../styles"

Item {
    id: root
    property string label: ""
    property string value: ""
    property string placeholder: ""
    property bool password: false
    property string hint: ""
    property alias text: input.text
    property alias inputItem: input
    signal edited(string t)
    signal accepted()

    implicitHeight: 62
    ColumnLayout {
        anchors.fill: parent
        spacing: 4
        Text {
            visible: root.label.length > 0
            text: root.label
            color: Theme.txt2
            font.family: "Segoe UI"
            font.pixelSize: Theme.fs(12)
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 38
            radius: 10
            color: Theme.bg
            border.width: 1
            border.color: input.activeFocus ? Theme.primary : Theme.border
            Behavior on border.color { ColorAnimation { duration: 150 } }
            TextInput {
                id: input
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: root.password ? 34 : 12
                verticalAlignment: TextInput.AlignVCenter
                color: Theme.txt
                selectionColor: Theme.primary
                selectedTextColor: "#fff"
                font.family: "Segoe UI"
                font.pixelSize: Theme.fs(13)
                echoMode: root.password && !showPwd.checked ? TextInput.Password : TextInput.Normal
                clip: true
                onTextEdited: root.edited(text)
                onAccepted: root.accepted()
                Text {
                    anchors.fill: parent
                    verticalAlignment: Text.AlignVCenter
                    visible: input.text.length === 0
                    text: root.placeholder
                    color: Theme.txt2
                    font: input.font
                }
            }
            // eye toggle
            Rectangle {
                visible: root.password
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                width: 28; height: 28
                radius: 8
                color: eyeMa.containsMouse ? Theme.elev : "transparent"
                Text {
                    anchors.centerIn: parent
                    text: showPwd.checked ? "◉" : "○"
                    color: Theme.txt2
                    font.pixelSize: Theme.fs(15)
                }
                CheckBox {
                    id: showPwd
                    visible: false
                }
                MouseArea {
                    id: eyeMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: showPwd.checked = !showPwd.checked
                }
            }
        }
        Text {
            visible: root.hint.length > 0
            text: root.hint
            color: Theme.txt2
            font.pixelSize: Theme.fs(11)
            font.family: "Segoe UI"
        }
    }
}
