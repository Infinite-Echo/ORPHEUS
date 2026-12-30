const socket = io();
let selectedNumber = null;

function sendCommand(command) {
    socket.emit('command', { command });
}

function resetUI() {
    document.getElementById('command-buttons').style.display = 'block';
    document.getElementById('number-buttons').style.display = 'none';
    document.getElementById('confirm-buttons').style.display = 'none';
    document.getElementById('stay-timer').style.display = 'none';
    document.getElementById('home-confirm').style.display = 'none';
    document.getElementById('tools-buttons').style.display = 'none';
    document.getElementById('station-creation-buttons').style.display = 'none';
    document.getElementById('save-station-buttons').style.display = 'none';
    document.getElementById('station-tools-zone').style.display = 'none';
    document.getElementById('map-tools-zone').style.display = 'none';
    document.getElementById('map-station-tools-zone').style.display = 'none';
}

// COME
function showNumberButtons() {
    document.getElementById('command-buttons').style.display = 'none';
    const container = document.getElementById('number-buttons');
    container.innerHTML = '';

    const backBtn = document.createElement('button');
    backBtn.className = 'command-btn back-btn';
    backBtn.innerText = 'Back';
    backBtn.onclick = resetUI;
    container.appendChild(backBtn);

    for (let i = 1; i <= 5; i++) {
        const btn = document.createElement('button');
        btn.className = 'command-btn number-btn' + String(i);
        btn.innerText = i;
        btn.onclick = () => {
            selectedNumber = i;
            container.style.display = 'none';
            document.getElementById('confirm-buttons').style.display = 'block';
        };
        container.appendChild(btn);
    }

    container.style.display = 'block';
}

function goBackToNumbers() {
    document.getElementById('confirm-buttons').style.display = 'none';
    document.getElementById('number-buttons').style.display = 'block';
}

function confirmNumber() {
    if (selectedNumber !== null) {
        sendCommand(`COME${selectedNumber}`);
    }
    selectedNumber = null;
    resetUI();
}

// STAY
function showStayTimer() {
    document.getElementById('command-buttons').style.display = 'none';
    document.getElementById('stay-timer').style.display = 'flex';
    document.getElementById('stay-timer').style.justifyContent = 'center';
    document.getElementById('stay-timer').style.gap = '10px';
}

function confirmStay() {
    let value = parseInt(document.getElementById('stay-time-input').value);
    if (isNaN(value) || value < 1 || value > 60) {
        document.getElementById('stay-time-input').value = '1';
    }
    else {
        sendCommand(`STAY${value}`);
        document.getElementById('stay-time-input').value = '';
        resetUI();
    }
}

function showToolsMenu() {
    document.getElementById('command-buttons').style.display = 'none';
    document.getElementById('station-creation-buttons').style.display = 'none';
    document.getElementById('station-tools-zone').style.display = 'none';
    document.getElementById('map-tools-zone').style.display = 'none';
    document.getElementById('tools-buttons').style.display = 'flex';
    document.getElementById('tools-buttons').style.justifyContent = 'center';
    document.getElementById('tools-buttons').style.gap = '10px';
    document.getElementById('map-select').value = sessionStorage.getItem('current_map');
    requestMap(document.getElementById('map-select'));
}

function showStationTools() {
    document.getElementById('tools-buttons').style.display = 'none';
    document.getElementById('station-creation-buttons').style.display = 'none';
    document.getElementById('save-station-buttons').style.display = 'none';
    document.getElementById('station-tools-zone').style.display = 'flex';
    document.getElementById('station-tools-zone').style.justifyContent = 'center';
    document.getElementById('station-tools-zone').style.gap = '10px';
}

function showCreateStation() {
    document.getElementById('tools-buttons').style.display = 'none';
    document.getElementById('station-tools-zone').style.display = 'none';
    document.getElementById('station-creation-buttons').style.display = 'flex';
    document.getElementById('station-creation-buttons').style.justifyContent = 'center';
    document.getElementById('station-creation-buttons').style.gap = '10px';
}

function showSaveStations() {
    document.getElementById('tools-buttons').style.display = 'none';
    document.getElementById('station-tools-zone').style.display = 'none';
    document.getElementById('save-station-buttons').style.display = 'flex';
    document.getElementById('save-station-buttons').style.justifyContent = 'center';
    document.getElementById('save-station-buttons').style.gap = '10px';
}

function showMapTools() {
    updateMapList();
    const map_select = document.getElementById('map-select').value = sessionStorage.getItem('current_map')
    document.getElementById('tools-buttons').style.display = 'none';
    document.getElementById('map-tools-zone').style.display = 'flex';
    document.getElementById('map-tools-zone').style.justifyContent = 'center';
    document.getElementById('map-tools-zone').style.gap = '10px';
    document.getElementById('command-buttons').style.display = 'none';
    document.getElementById('map-station-tools-zone').style.display = 'none';
}

function showMapStationSelection() {
    console.log("About to update");
    updateStationList();
    const map_select = document.getElementById('station-file-select').value = sessionStorage.getItem('current_station_file')
    document.getElementById('tools-buttons').style.display = 'none';
    document.getElementById('map-tools-zone').style.display = 'none';
    document.getElementById('command-buttons').style.display = 'none';
    document.getElementById('station-overlay-image').style.visibility = 'visible';
    document.getElementById('map-station-tools-zone').style.display = 'flex';
    document.getElementById('map-station-tools-zone').style.justifyContent = 'center';
    document.getElementById('map-station-tools-zone').style.gap = '10px';
}

function requestMap(selectElement) {
    const selectedMap = selectElement.value;
    socket.emit('request_map', { 'map_name':selectedMap });
}

function requestStationFile(selectElement) {
    const selectedStationFile = selectElement.value;
    socket.emit('request_station', { 'station_file_name':selectedStationFile });
    document.getElementById('station-overlay-image').style.visibility = 'visible';
}

function confirmMap() {
    const selectedMap = document.getElementById('map-select').value;
    socket.emit('change_map', {'map_name':selectedMap});
    sessionStorage.setItem('current_map', selectedMap);
    socket.emit('update_station_list', {'map_name':selectedMap});
}

function confirmStationFile() {
    const selectedStationFile = document.getElementById('station-file-select').value;
    socket.emit('change_station_file', {'station_file_name':selectedStationFile});
    sessionStorage.setItem('current_station_file', selectedStationFile);
    resetUI();
}

function syncSelectOptionsWithSession(selectId, sessionKey) {
    const select = document.getElementById(selectId);
    if (!select) {
        console.warn(`Select element with ID '${selectId}' not found.`);
        return;
    }

    console.log(sessionStorage.getItem(sessionKey)); 
    const storedValues = JSON.parse(sessionStorage.getItem(sessionKey)) || [];

    // Create a Set for faster lookup
    const storedSet = new Set(storedValues);

    // Remove options that aren't in the session values
    for (let i = select.options.length - 1; i >= 0; i--) {
        const option = select.options[i];
        if (!storedSet.has(option.value)) {
            select.remove(i);
        }
    }

    // Add options that are in session but not in the select
    const currentValues = new Set(Array.from(select.options).map(opt => opt.value));
    storedValues.forEach(value => {
        if (!currentValues.has(value)) {
            const newOption = new Option(value, value);
            select.add(newOption);
        }
    });
}


function confirmStationCreation() {
    let value = parseInt(document.getElementById('tools-station-id-input').value);
    if (isNaN(value) || value < 0 || value > 5) {
        document.getElementById('tools-station-id-input').value = '1';
    }
    else {
        sendCommand(`CREATESTATION${value}`);
        document.getElementById('tools-station-id-input').value = '';
        resetUI();
    }
}

function saveStations() {
    let value = document.getElementById('station-filename-input').value;
    sendCommand(`SAVESTATIONS${value}`);
    document.getElementById('tools-station-id-input').value = '';
    resetUI();
}

function updateStationList() {
    syncSelectOptionsWithSession('station-file-select', 'station_file_list');
}

function updateMapList() {
    syncSelectOptionsWithSession('map-select', 'map_list');
}

// HOME
function showHomeConfirm() {
    document.getElementById('command-buttons').style.display = 'none';
    document.getElementById('home-confirm').style.display = 'block';
}

function confirmHome() {
    sendCommand('HOME');
    resetUI();
}

// Joystick
const joystick = nipplejs.create({
    zone: document.getElementById('joystick-zone'),
    mode: 'static',
    position: { left: '50%', top: '50%' },
    color: '#F0EBD8'
});

let currentLinear = 0;
let currentAngular = 0;
let sendingInterval = null;

joystick.on('move', function (evt, data) {
    if (data && data.vector) {
        currentLinear = data.vector.y * 0.5;
        currentAngular = -data.vector.x * 1.0;

        // If we're not already sending, start
        if (!sendingInterval) {
            sendingInterval = setInterval(() => {
                if (currentLinear !== 0 || currentAngular !== 0) {
                    socket.emit('joystick', {
                        linear: currentLinear,
                        angular: currentAngular
                    });
                }
            }, 500); // Send every 0.5 sec
        }
    }
});

joystick.on('end', function () {
    // Stop the interval when joystick is released
    if (sendingInterval) {
        clearInterval(sendingInterval);
        sendingInterval = null;
    }

    // Send one last zero command
    socket.emit('joystick', {
        linear: 0,
        angular: 0
    });

    currentLinear = 0;
    currentAngular = 0;
});

// Status + battery
socket.on('status', function (data) {
    document.getElementById('status').textContent = 'STATUS: ' + data.status;
});

socket.on('battery', function (data) {
    const level = data.percentage;
    document.querySelector('#battery span').textContent = level + '%';
    const batteryBar = document.getElementById('battery-level');
    batteryBar.style.width = level + '%';
    batteryBar.style.backgroundColor = level > 50 ? 'limegreen' : level > 20 ? 'orange' : 'red';
});

socket.on('map_data', (msg) => {
    const img = document.getElementById('map-image');
    img.src = 'data:image/png;base64,' + msg.data;
});

socket.on('station_overlay_data', (msg) => {
    const img = document.getElementById('station-overlay-image');
    img.src = 'data:image/png;base64,' + msg.data;
});

socket.on('update_station_list', function (data) {
    sessionStorage.setItem(data._key, JSON.stringify(data._value));
    showMapStationSelection();
})

socket.on('update_storage', function (data) {
    sessionStorage.setItem(data._key, JSON.stringify(data._value));
})

socket.on('init', function (data) {
    sessionStorage.setItem('status', data.status);
    // sessionStorage.setItem('battery_percentage', data.battery_percentage);
    sessionStorage.setItem('current_map', data.current_map);
    sessionStorage.setItem('current_station_file', data.current_station_file);
    sessionStorage.setItem('map_list', JSON.stringify(data.map_list));
    sessionStorage.setItem('station_file_list', JSON.stringify(data.station_list));
});