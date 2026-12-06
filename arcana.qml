import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Shapes

ApplicationWindow {
    id: root
    visible: true
    width: 1440
    height: 920
    minimumWidth: 940
    minimumHeight: 700
    title: "Arcana  ·  Voice companion"
    color: "transparent"

    property real phase: 0
    property color accent: bridge.accent
    property string brandFont: "Georgia"

    function openPage(name) {
        if (bridge.panel === name && toolDrawer.opened) {
            toolDrawer.close()
            bridge.closePanel()
        } else {
            bridge.showPanel(name)
            toolDrawer.open()
        }
    }

    onClosing: function(close) {
        if (bridge.busy || bridge.listening || bridge.liveActive) {
            close.accepted = false
            bridge.showPanel("Tools")
            toolDrawer.open()
        } else {
            bridge.shutdown()
        }
    }

    Timer {
        interval: 35
        running: true
        repeat: true
        onTriggered: {
            root.phase = root.phase + 0.026
            coreCanvas.requestPaint()
        }
    }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: bridge.glassEnabled ? "#bc151322" : "#151322" }
            GradientStop { position: 0.45; color: bridge.glassEnabled ? "#c410101a" : "#10101a" }
            GradientStop { position: 1.0; color: bridge.glassEnabled ? "#d00b0c14" : "#0b0c14" }
        }
    }

    Shape {
        width: 620; height: 620
        x: root.width * 0.34 - width / 2; y: -360
        ShapePath {
            startX: 310; startY: 0
            closed: true
            strokeWidth: 0
            fillGradient: RadialGradient {
                centerX: 310; centerY: 310; centerRadius: 310
                GradientStop { position: 0.0; color: "#332e5c99" }
                GradientStop { position: 1.0; color: "#00111122" }
            }
            PathArc { x: 310; y: 620; radiusX: 310; radiusY: 310; useLargeArc: false }
            PathArc { x: 310; y: 0; radiusX: 310; radiusY: 310; useLargeArc: false }
        }
    }

    Shape {
        width: 680; height: 680
        x: root.width * 0.75 - width / 2; y: root.height * 0.57 - height / 2
        ShapePath {
            startX: 340; startY: 0
            closed: true
            strokeWidth: 0
            fillGradient: RadialGradient {
                centerX: 340; centerY: 340; centerRadius: 340
                GradientStop { position: 0.0; color: "#251d427a" }
                GradientStop { position: 1.0; color: "#00111122" }
            }
            PathArc { x: 340; y: 680; radiusX: 340; radiusY: 340; useLargeArc: false }
            PathArc { x: 340; y: 0; radiusX: 340; radiusY: 340; useLargeArc: false }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 18

        Rectangle {
            id: rail
            Layout.preferredWidth: 78
            Layout.fillHeight: true
            radius: 24
            color: "#701a1929"
            border.color: "#36ffffff"
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 10

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 52
                    radius: 16
                    color: "#28a98bff"
                    border.color: "#6ca98bff"
                    Text { anchors.centerIn: parent; text: "✦"; color: "#e8ddff"; font.pixelSize: 27 }
                }
                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#2bffffff"; Layout.topMargin: 2; Layout.bottomMargin: 5 }

                RailButton { iconText: "◉"; label: "VOICE"; active: true; onClicked: root.openPage("Tools") }
                RailButton { iconText: "⌘"; label: "TOOLS"; onClicked: root.openPage("Tools") }
                RailButton { iconText: "✧"; label: "MEMORY"; onClicked: root.openPage("Memories") }
                RailButton { iconText: "↗"; label: "LINKS"; onClicked: root.openPage("Connections") }

                Item { Layout.fillHeight: true }
                RailButton { iconText: "⚙"; label: "SETTINGS"; onClicked: root.openPage("Settings") }
            }
        }

        ColumnLayout {
            id: workspace
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 74
                spacing: 14

                ColumnLayout {
                    spacing: 0
                    Text {
                        text: "Arcana"
                        color: "#f8f3ff"
                        font.family: root.brandFont
                        font.italic: true
                        font.pixelSize: 31
                        font.letterSpacing: 0.4
                    }
                    Text {
                        text: "A voice that moves with you"
                        color: "#9c98ae"
                        font.family: "Segoe UI"
                        font.pixelSize: 11
                    }
                }
                Item { Layout.fillWidth: true }

                Rectangle {
                    Layout.preferredWidth: statusLabel.implicitWidth + 24
                    Layout.preferredHeight: 36
                    radius: 18
                    color: bridge.liveActive ? "#28358c72" : "#251f2d3b"
                    border.color: bridge.liveActive ? "#5572efc3" : "#32ffffff"
                    Row {
                        anchors.centerIn: parent
                        spacing: 8
                        Rectangle { width: 7; height: 7; radius: 4; color: bridge.liveActive ? "#84f0cb" : accent; anchors.verticalCenter: parent.verticalCenter }
                        Text { id: statusLabel; text: bridge.status; color: "#d7d0e8"; font.family: "Segoe UI"; font.pixelSize: 10 }
                    }
                }

                ToolButton {
                    text: "◌"
                    font.pixelSize: 18
                    onClicked: colorDialog.open()
                    background: Rectangle { radius: 13; color: "#561d1a2a"; border.color: "#35ffffff" }
                    contentItem: Text { text: parent.text; color: accent; font: parent.font; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    ToolTip.visible: hovered; ToolTip.text: "Change Arcana's color"
                }
            }

            Rectangle {
                id: coreCard
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 320
                Layout.maximumHeight: root.height * 0.55
                radius: 28
                color: "#491a1928"
                border.color: "#42ffffff"

                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: 27
                    color: "transparent"
                    border.color: "#20ffffff"
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 0

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: bridge.liveActive ? "LIVE VOICE" : "VOICE CORE"; color: "#b9b1ca"; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 2 }
                        Item { Layout.fillWidth: true }
                        Text { text: bridge.listening ? "LISTENING" : (bridge.busy ? "THINKING" : "STANDBY"); color: bridge.listening ? accent : "#88849a"; font.family: "Segoe UI"; font.pixelSize: 9; font.bold: true; font.letterSpacing: 1.3 }
                    }

                    Item { Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 230
                        Canvas {
                            id: coreCanvas
                            anchors.centerIn: parent
                            width: Math.min(parent.width, parent.height) * 0.91
                            height: width
                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.clearRect(0, 0, width, height)
                                var cx = width / 2
                                var cy = height / 2
                                var base = Math.min(width, height) * 0.25
                                var mic = bridge.micLevel
                                var voice = bridge.arcanaLevel
                                var system = bridge.systemAudioActive ? bridge.systemLevel : 0
                                var accentColor = root.accent

                                var glow = ctx.createRadialGradient(cx, cy, base * 0.08, cx, cy, base * 1.2)
                                glow.addColorStop(0, "#d9c9ff")
                                glow.addColorStop(0.13, "#a98bff")
                                glow.addColorStop(0.38, "#554382")
                                glow.addColorStop(1, "#00100e1a")
                                ctx.beginPath()
                                ctx.arc(cx, cy, base * (0.65 + mic * 0.10), 0, Math.PI * 2)
                                ctx.fillStyle = glow
                                ctx.fill()

                                for (var i = 0; i < 7; i++) {
                                    var radius = base * (0.72 + i * 0.14)
                                    ctx.beginPath()
                                    ctx.arc(cx, cy, radius + Math.sin(root.phase * 3 + i) * (2 + mic * 7), 0, Math.PI * 2)
                                    ctx.lineWidth = i === 0 ? 2.4 : (i % 2 ? 1.2 : 0.8)
                                    ctx.strokeStyle = i < 3 ? accentColor : (i < 5 ? "#8de7ef" : "#d5a3ff")
                                    ctx.globalAlpha = 0.22 + (i < 2 ? mic * 0.55 : voice * 0.32) + system * 0.18
                                    ctx.stroke()
                                }

                                for (var j = 0; j < 4; j++) {
                                    var r = base * (1.60 + j * 0.10)
                                    ctx.beginPath()
                                    ctx.arc(cx, cy, r, root.phase * (j % 2 ? -0.3 : 0.22) + j, root.phase * (j % 2 ? -0.3 : 0.22) + j + Math.PI * (0.38 + voice * 0.22), false)
                                    ctx.strokeStyle = j % 2 ? "#dcadff" : "#8de7ef"
                                    ctx.lineWidth = 2
                                    ctx.globalAlpha = 0.48 + mic * 0.36 + voice * 0.3
                                    ctx.stroke()
                                }

                                ctx.globalAlpha = 1
                                ctx.beginPath()
                                ctx.arc(cx, cy, base * 0.42, 0, Math.PI * 2)
                                ctx.fillStyle = "#211b35"
                                ctx.fill()
                                ctx.strokeStyle = "#95e5f0"
                                ctx.lineWidth = 1.4
                                ctx.stroke()
                                ctx.font = "30px Segoe UI Symbol"
                                ctx.fillStyle = "#f2eaff"
                                ctx.textAlign = "center"
                                ctx.textBaseline = "middle"
                                ctx.fillText("✦", cx, cy + 1)
                            }
                        }
                    }

                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 16
                        SignalPill { title: "YOU"; tint: "#8feaf2"; activeLevel: bridge.micLevel }
                        SignalPill { title: "ARCANA"; tint: accent; activeLevel: bridge.arcanaLevel }
                        SignalPill { title: "PC AUDIO"; tint: "#e8a6f5"; activeLevel: bridge.systemAudioActive ? bridge.systemLevel : 0 }
                    }
                }
            }

            Rectangle {
                id: chatCard
                Layout.fillWidth: true
                Layout.preferredHeight: root.height * 0.34
                Layout.minimumHeight: 220
                radius: 25
                color: "#52171522"
                border.color: "#3dffffff"

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Conversation"; color: "#f3effa"; font.family: "Segoe UI"; font.pixelSize: 13; font.bold: true }
                        Item { Layout.fillWidth: true }
                        Text { text: "PRIVATE ON THIS DEVICE"; color: "#777286"; font.family: "Segoe UI"; font.pixelSize: 8; font.letterSpacing: 1 }
                    }

                    ListView {
                        id: conversation
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        model: bridge.messages
                        onCountChanged: Qt.callLater(positionViewAtEnd)
                        delegate: Rectangle {
                            width: conversation.width
                            height: messageText.implicitHeight + 16
                            radius: 12
                            color: modelData.speaker === "YOU" ? "#321f2840" : (modelData.speaker === "SYSTEM" ? "#251c2230" : "#32221c35")
                            border.color: modelData.speaker === "YOU" ? "#278feaf2" : "#24ffffff"
                            Column {
                                anchors.fill: parent
                                anchors.margins: 8
                                spacing: 3
                                Text {
                                    text: modelData.speaker
                                    color: modelData.speaker === "YOU" ? "#8feaf2" : (modelData.speaker === "SYSTEM" ? "#a7a1b3" : accent)
                                    font.family: "Segoe UI"; font.pixelSize: 8; font.bold: true; font.letterSpacing: 1
                                }
                                Text {
                                    id: messageText
                                    width: parent.width
                                    text: modelData.text
                                    color: "#e4e0ec"
                                    font.family: "Segoe UI"
                                    font.pixelSize: 11
                                    wrapMode: Text.Wrap
                                }
                            }
                        }
                        ScrollBar.vertical: ScrollBar { active: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        TextField {
                            id: messageEntry
                            Layout.fillWidth: true
                            placeholderText: "Message Arcana…"
                            color: "#f4efff"
                            placeholderTextColor: "#858095"
                            font.family: "Segoe UI"; font.pixelSize: 12
                            selectByMouse: true
                            onAccepted: { bridge.sendMessage(text); clear() }
                            background: Rectangle { radius: 15; color: "#5511101a"; border.color: "#43ffffff" }
                        }

                        ActionButton { label: bridge.listening ? "…" : "LISTEN"; accentColor: "#8feaf2"; onClicked: bridge.listen() }
                        ActionButton { label: bridge.busy ? "WAIT" : "SEND"; accentColor: accent; onClicked: { bridge.sendMessage(messageEntry.text); messageEntry.clear() } }
                        ActionButton { label: bridge.liveActive ? "END LIVE" : "LIVE"; accentColor: bridge.liveActive ? "#ffc878" : "#c5a7ff"; onClicked: bridge.toggleLive() }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 34
                spacing: 8
                Text { text: "Arcana"; color: accent; font.family: root.brandFont; font.italic: true; font.pixelSize: 14 }
                Text { text: "is here when you need her."; color: "#777286"; font.family: "Segoe UI"; font.pixelSize: 10 }
                Item { Layout.fillWidth: true }
                ToolButton {
                    text: bridge.voiceEnabled ? "VOICE ON" : "VOICE OFF"
                    onClicked: bridge.toggleVoice()
                    contentItem: Text { text: parent.text; color: parent.hovered ? accent : "#9b96aa"; font.family: "Segoe UI"; font.pixelSize: 9; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    background: Rectangle { color: "transparent" }
                }
            }
        }
    }

    Drawer {
        id: toolDrawer
        edge: Qt.RightEdge
        width: Math.min(420, root.width * 0.88)
        height: root.height
        modal: false
        dim: false
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        onClosed: bridge.closePanel()
        background: Rectangle {
            color: "#f0151422"
            border.color: "#58ffffff"
            Rectangle { anchors.left: parent.left; width: 1; height: parent.height; color: "#5ca98bff" }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 22
            spacing: 16

            RowLayout {
                Layout.fillWidth: true
                ColumnLayout {
                    spacing: 2
                    Text { text: bridge.panel; color: "#f4efff"; font.family: root.brandFont; font.italic: true; font.pixelSize: 25 }
                    Text { text: "Arcana workspace"; color: "#8e899f"; font.family: "Segoe UI"; font.pixelSize: 10 }
                }
                Item { Layout.fillWidth: true }
                ToolButton { text: "✕"; onClicked: toolDrawer.close(); contentItem: Text { text: parent.text; color: "#b5afc2"; font.pixelSize: 18; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter } background: Rectangle { color: "transparent" } }
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ColumnLayout {
                    width: toolDrawer.width - 44
                    spacing: 12

                    Rectangle {
                        visible: bridge.panel === "Settings"
                        Layout.fillWidth: true
                        implicitHeight: settingsColumn.implicitHeight + 32
                        radius: 20
                        color: "#701b1928"; border.color: "#39ffffff"
                        ColumnLayout {
                            id: settingsColumn
                            anchors.fill: parent; anchors.margins: 16; spacing: 12
                            Text { text: "VOICE"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5 }
                            Text { text: "Choose Arcana's natural speaking voice"; color: "#c6c0d0"; font.pixelSize: 11 }
                            ComboBox {
                                id: voiceProfile
                                Layout.fillWidth: true
                                model: ["British Female", "British Male", "Russian Female", "Russian Male"]
                                currentIndex: Math.max(0, model.indexOf(bridge.voiceProfile))
                            }
                            Text { text: "Delivery"; color: "#c6c0d0"; font.pixelSize: 11 }
                            ComboBox {
                                id: voiceStyle
                                Layout.fillWidth: true
                                model: ["Natural", "Warm & relaxed", "Bright & expressive"]
                                currentIndex: Math.max(0, model.indexOf(bridge.voiceStyle))
                            }
                            ActionButton {
                                label: "PREVIEW SELECTED VOICE"
                                accentColor: accent
                                onClicked: bridge.previewVoice(voiceProfile.currentText, voiceStyle.currentText)
                            }
                            Text { text: "Response style"; color: "#c6c0d0"; font.pixelSize: 11 }
                            ComboBox { id: responseStyle; Layout.fillWidth: true; model: ["Concise", "Balanced", "Detailed"]; currentIndex: Math.max(0, model.indexOf(bridge.responseStyle)) }
                            ActionButton { label: "SAVE SETTINGS"; accentColor: accent; onClicked: bridge.saveSettings(voiceProfile.currentText, responseStyle.currentText, voiceStyle.currentText) }
                            Text {
                                text: "Natural chat speech uses Gemini TTS and your API quota. Live Talk uses Google's closest built-in voice."
                                color: "#898397"; font.family: "Segoe UI"; font.pixelSize: 9; wrapMode: Text.Wrap; Layout.fillWidth: true
                            }
                            Text { text: "THEME"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5 }
                            RowLayout {
                                spacing: 10
                                Repeater {
                                    model: ["#a98bff", "#7f9dff", "#f095d3", "#62dfc2", "#f3b86b", "#eef0ff"]
                                    delegate: Rectangle {
                                        required property string modelData
                                        width: 28; height: 28; radius: 14; color: modelData
                                        border.color: "#dfffffff"; border.width: bridge.accent === modelData ? 2 : 1
                                        MouseArea { anchors.fill: parent; onClicked: bridge.setAccent(modelData) }
                                    }
                                }
                                ToolButton { text: "Custom…"; onClicked: colorDialog.open() }
                            }
                        }
                    }

                    Rectangle {
                        visible: bridge.panel === "Tools"
                        Layout.fillWidth: true
                        implicitHeight: toolsColumn.implicitHeight + 32
                        radius: 20; color: "#701b1928"; border.color: "#39ffffff"
                        ColumnLayout {
                            id: toolsColumn
                            anchors.fill: parent; anchors.margins: 16; spacing: 12
                            Text { text: "VOICE & DESKTOP"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5 }
                            Text { text: "The speaker meter reads volume locally while enabled. It does not save or upload audio."; color: "#aaa5b6"; font.family: "Segoe UI"; font.pixelSize: 10; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            ActionButton { label: bridge.systemAudioActive ? "STOP PC AUDIO METER" : "START PC AUDIO METER"; accentColor: "#e5a4f2"; onClicked: bridge.toggleSystemAudio() }
                            ActionButton { label: bridge.wakeEnabled ? "TURN WAKE WORD OFF" : "TURN WAKE WORD ON"; accentColor: "#91e7d0"; onClicked: bridge.toggleWakeWord() }
                            Text { text: "WEATHER"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5; Layout.topMargin: 8 }
                            Text { text: bridge.weather; color: "#eee8f7"; font.family: "Segoe UI"; font.pixelSize: 14; font.bold: true }
                            Text { text: bridge.weatherDetail; color: "#a29cad"; font.family: "Segoe UI"; font.pixelSize: 10; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            ActionButton { label: "CHECK WEATHER"; accentColor: accent; onClicked: bridge.refreshWeather() }
                            Text { text: "REMINDERS"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5; Layout.topMargin: 8 }
                            TextField { id: reminderTitle; Layout.fillWidth: true; placeholderText: "What should Arcana remind you about?"; color: "#eee8f7"; background: Rectangle { radius: 10; color: "#48100e18"; border.color: "#2fffffff" } }
                            ActionButton { label: "REMIND ME IN 5 MIN"; accentColor: accent; onClicked: { bridge.addReminder(reminderTitle.text); reminderTitle.clear() } }
                            Text { text: "QUICK LINKS"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5; Layout.topMargin: 8 }
                            RowLayout {
                                ActionButton { label: "BROWSER"; accentColor: "#9edbf2"; onClicked: Qt.openUrlExternally("https://www.google.com") }
                                ActionButton { label: "YOUTUBE"; accentColor: "#ee8d9e"; onClicked: Qt.openUrlExternally("https://www.youtube.com") }
                            }
                        }
                    }

                    Rectangle {
                        visible: bridge.panel === "Memories"
                        Layout.fillWidth: true
                        implicitHeight: memoriesColumn.implicitHeight + 32
                        radius: 20; color: "#701b1928"; border.color: "#39ffffff"
                        ColumnLayout {
                            id: memoriesColumn
                            anchors.fill: parent; anchors.margins: 16; spacing: 10
                            Text { text: "YOUR SAVED NOTES"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5 }
                            TextField { id: memorySearch; Layout.fillWidth: true; placeholderText: "Search memories…"; color: "#eee8f7"; onTextChanged: bridge.loadMemories(text); background: Rectangle { radius: 10; color: "#48100e18"; border.color: "#2fffffff" } }
                            Repeater {
                                model: bridge.memories
                                delegate: Rectangle {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    implicitHeight: memoryRow.implicitHeight + 18
                                    radius: 12; color: "#3a222033"; border.color: "#28ffffff"
                                    RowLayout {
                                        id: memoryRow
                                        anchors.fill: parent; anchors.margins: 9; spacing: 8
                                        Text { text: modelData.text; color: "#ddd7e7"; font.family: "Segoe UI"; font.pixelSize: 10; wrapMode: Text.Wrap; Layout.fillWidth: true }
                                        ToolButton { text: "×"; onClicked: bridge.forgetMemory(modelData.id); contentItem: Text { text: parent.text; color: "#b9a8d8"; font.pixelSize: 16; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter } background: Rectangle { color: "transparent" } }
                                    }
                                }
                            }
                            Text { visible: bridge.memories.length === 0; text: "No saved notes yet."; color: "#8f899d"; font.pixelSize: 10 }
                        }
                    }

                    Rectangle {
                        visible: bridge.panel === "Connections"
                        Layout.fillWidth: true
                        implicitHeight: connectionsColumn.implicitHeight + 32
                        radius: 20; color: "#701b1928"; border.color: "#39ffffff"
                        ColumnLayout {
                            id: connectionsColumn
                            anchors.fill: parent; anchors.margins: 16; spacing: 10
                            Text { text: "GOOGLE"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5 }
                            Text { text: "Choose read-only services. Sign-in opens in your browser; Arcana never asks for your Google password."; color: "#aaa5b6"; font.family: "Segoe UI"; font.pixelSize: 10; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            CheckBox { id: calendarBox; text: "Calendar · upcoming events"; checked: true }
                            CheckBox { id: driveBox; text: "Drive · file names"; checked: true }
                            CheckBox { id: gmailBox; text: "Gmail · recent headers only" }
                            ActionButton { label: "CONNECT GOOGLE"; accentColor: accent; onClicked: { var selected=[]; if(calendarBox.checked) selected.push("calendar"); if(driveBox.checked) selected.push("drive"); if(gmailBox.checked) selected.push("gmail"); bridge.connectGoogle(selected) } }
                            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#2bffffff"; Layout.topMargin: 8; Layout.bottomMargin: 8 }
                            Text { text: "INSTAGRAM"; color: accent; font.family: "Segoe UI"; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5 }
                            Text { text: "Open Instagram in your browser. Account linking depends on Meta's supported account types and app setup."; color: "#aaa5b6"; font.family: "Segoe UI"; font.pixelSize: 10; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            ActionButton { label: "OPEN INSTAGRAM"; accentColor: "#f095d3"; onClicked: bridge.openInstagram() }
                        }
                    }

                    Item { Layout.fillWidth: true; Layout.preferredHeight: 12 }
                }
            }
        }
    }

    ColorDialog {
        id: colorDialog
        title: "Choose Arcana's accent color"
        selectedColor: accent
        onAccepted: bridge.setAccent(selectedColor.toString())
    }

    Connections {
        target: bridge
        function onStateChanged() { coreCanvas.requestPaint() }
    }

    component RailButton: Item {
        id: control
        property string iconText: "•"
        property string label: ""
        property bool active: false
        signal clicked()
        Layout.fillWidth: true
        Layout.preferredHeight: 60
        Rectangle {
            anchors.fill: parent
            radius: 15
            color: control.active ? "#382c2550" : (mouse.containsMouse ? "#281f1c2e" : "transparent")
            border.color: control.active ? "#52a98bff" : "transparent"
            Column {
                anchors.centerIn: parent; spacing: 3
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: control.iconText; color: control.active ? accent : "#aaa4b6"; font.pixelSize: 18 }
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: control.label; color: control.active ? "#ded4f6" : "#847f91"; font.family: "Segoe UI"; font.pixelSize: 7; font.bold: true; font.letterSpacing: 0.8 }
            }
        }
        MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; onClicked: control.clicked() }
    }

    component ActionButton: Button {
        id: control
        property string label: ""
        property color accentColor: root.accent
        text: label
        implicitHeight: 38
        background: Rectangle {
            radius: 12
            color: control.down ? Qt.darker(control.accentColor, 1.35) : (control.hovered ? "#4c302849" : "#321f1b30")
            border.color: control.hovered ? Qt.alpha(control.accentColor, 0.75) : "#2fffffff"
        }
        contentItem: Text {
            text: control.label
            color: control.hovered ? "#ffffff" : control.accentColor
            font.family: "Segoe UI"; font.pixelSize: 9; font.bold: true; font.letterSpacing: 0.6
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    component SignalPill: Rectangle {
        property string title: ""
        property color tint: root.accent
        property real activeLevel: 0
        implicitWidth: labelText.implicitWidth + 24
        implicitHeight: 27
        radius: 14
        color: "#271b1928"
        border.color: Qt.alpha(tint, 0.35 + Math.min(0.55, activeLevel))
        Row {
            anchors.centerIn: parent; spacing: 7
            Rectangle { width: 6 + Math.min(4, activeLevel * 5); height: width; radius: width/2; color: tint; anchors.verticalCenter: parent.verticalCenter }
            Text { id: labelText; text: parent.parent.title; color: "#bdb7c8"; font.family: "Segoe UI"; font.pixelSize: 8; font.bold: true; font.letterSpacing: 1 }
        }
    }
}
