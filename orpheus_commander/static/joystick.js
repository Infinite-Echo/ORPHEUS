const joystick = document.getElementById("joystick");

let isDragging = false;

joystick.addEventListener("mousedown", () => {
    isDragging = true;
});

document.addEventListener("mouseup", () => {
    isDragging = false;
    joystick.style.left = "0px";
    joystick.style.top = "0px";
});

document.addEventListener("mousemove", (event) => {
    if (!isDragging) return;

    const rect = joystick.parentElement.getBoundingClientRect();
    const x = event.clientX - rect.left - joystick.clientWidth / 2;
    const y = event.clientY - rect.top - joystick.clientHeight / 2;

    joystick.style.left = `${x}px`;
    joystick.style.top = `${y}px`;
});
