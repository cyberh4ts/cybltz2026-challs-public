using UnityEngine;

public class Player : MonoBehaviour
{
    public float moveSpeed = 6f;
    public float jumpSpeed = 7f;
    public float gravity = -20f;
    public float lookSpeed = 2f;
    public float fallLimit = 20f;
    public Vector3 spawn;
    public Vector3 velocity;

    CharacterController cc;
    Transform cam;
    float pitch;
    float lastGroundY;

    public void Init(Camera camera, Vector3 spawnPoint)
    {
        spawn = spawnPoint;
        transform.position = spawn;
        lastGroundY = spawn.y;
        cc = gameObject.AddComponent<CharacterController>();
        cc.height = 1.8f;
        cc.radius = 0.4f;
        cc.minMoveDistance = 0f; // otherwise tiny per-frame moves are dropped at very high frame rates
        cam = camera.transform;
        cam.SetParent(transform, false);
        cam.localPosition = new Vector3(0, 0.7f, 0);
        cam.localRotation = Quaternion.identity;
        Cursor.lockState = CursorLockMode.Locked;
    }

    void Update()
    {
        if (Input.GetKeyDown(KeyCode.Escape)) Cursor.lockState = CursorLockMode.None;
        if (Input.GetMouseButtonDown(0)) Cursor.lockState = CursorLockMode.Locked;

        if (Cursor.lockState == CursorLockMode.Locked)
        {
            transform.Rotate(0, Input.GetAxis("Mouse X") * lookSpeed, 0);
            pitch = Mathf.Clamp(pitch - Input.GetAxis("Mouse Y") * lookSpeed, -89f, 89f);
            cam.localRotation = Quaternion.Euler(pitch, 0, 0);
        }

        Vector3 move = transform.right * Input.GetAxisRaw("Horizontal") + transform.forward * Input.GetAxisRaw("Vertical");
        if (move.sqrMagnitude > 1f) move.Normalize();

        if (cc.isGrounded)
        {
            velocity.y = -1f;
            lastGroundY = transform.position.y;
            if (Input.GetButtonDown("Jump")) velocity.y = jumpSpeed;
        }
        velocity.y += gravity * Time.deltaTime;

        if (cc.enabled) cc.Move((move * moveSpeed + Vector3.up * velocity.y) * Time.deltaTime);

        // Fell well below the last pad we stood on: back to the very start.
        if (transform.position.y < lastGroundY - fallLimit) Respawn();
    }

    public void Respawn()
    {
        // A CharacterController overrides transform writes unless it is disabled first.
        cc.enabled = false;
        transform.position = spawn;
        velocity = Vector3.zero;
        lastGroundY = spawn.y;
        cc.enabled = true;
    }
}
