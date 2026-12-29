import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../styles"
import "../components"

// simple confirmation modal: openFor(...) sets state, emits confirmed
Item {
    id: root
    property int pendingIndex: -1
    property string pendingEmail: ""
    property string title: "Xác nhận"
    property string body: ""
    signal confirmed()

    function openFor(index, email, titleText, bodyText) {
        pendingIndex = index
        pendingEmail = email || ""
        if (titleText) title = titleText
        body = bodyText || ("Xoá tài khoản " + (email || "") + " khỏi danh sách?")
        popup.open()
    }

    Popup {
        id: popup
        modal: true
        dim: true
        Overlay.modal: Rectangle { color: "#99000000" }
        anchors.centerIn: Overlay.overlay
        width: 440
        padding: 0
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 180 } }
        exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }

        background: Rectangle { color: Theme.surf; radius: 16; border.color: Theme.border; border.width: 1 }

        contentItem: ColumnLayout {
            spacing: 14
            anchors.fill: parent
            anchors.margins: 20
            Text { text: root.title; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(17); font.weight: Font.DemiBold; Layout.fillWidth: true }
            Text { text: root.body; color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                AppButton { text: "Huỷ"; ghost: true; implicitWidth: 100; onClicked: popup.close() }
                AppButton { text: "Xác nhận"; color: Theme.danger; implicitWidth: 120; onClicked: { popup.close(); root.confirmed() } }
            }
        }
    }
}
