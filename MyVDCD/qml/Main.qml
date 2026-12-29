import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "styles"
import "components"
import "pages"
import "dialogs"

ApplicationWindow {
    id: win
    width: 1440
    height: 900
    minimumWidth: 1180
    minimumHeight: 720
    visible: true
    color: Theme.bg
    title: "MyVDCD 2.0 — Auto Attendance System"

    Binding { target: Theme; property: "scale"; value: bridge.settings.fontScale || 1.0 }

    property int pageIndex: 0
    property var pageTitles: ["Overview", "Accounts", "Attendance", "Console", "Automation", "Settings"]

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            Layout.fillHeight: true
            Layout.preferredWidth: 228
            currentIndex: win.pageIndex
            onSelected: function (i) { win.pageIndex = i }
        }
        Rectangle { width: 1; Layout.fillHeight: true; color: Theme.border }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            TopHeader {
                Layout.fillWidth: true
                title: win.pageTitles[win.pageIndex]
                online: bridge.online
            }

            StackLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: win.pageIndex

                DashboardPage {}
                AccountsPage {
                    id: accountsPage
                    onRequestAdd: accountDlg.openFor(-1, null)
                    onRequestEdit: function (i) { accountDlg.openFor(i, bridge.accounts[i]) }
                }
                AttendancePage {}
                ConsolePage {}
                BatchPage {}
                SettingsPage {}
            }
        }
    }

    AccountDialog { id: accountDlg }

    // ── toasts ──
    ListModel { id: toastModel }
    Connections {
        target: bridge
        function onToast(message, kind) {
            toastModel.append({ "message": message, "kind": kind })
            if (toastModel.count > 4) toastModel.remove(0)
        }
    }
    Column {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 18
        spacing: 8
        Repeater {
            model: toastModel
            delegate: ToastItem {
                required property int index
                required property string message
                required property string kind
                opacity: 0
                NumberAnimation on opacity { from: 0; to: 1; duration: 250; running: true }
                Timer { interval: 3200; running: true; onTriggered: toastModel.remove(index) }
            }
        }
    }
}
