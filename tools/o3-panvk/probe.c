// SPDX-License-Identifier: MIT
// No GPU required. Load the ICD exactly as a loader would, without submitting work.
#include <vulkan/vk_icd.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed: %s\n", #x); return 1; } } while (0)
int main(int argc, char **argv) {
    CHECK(argc == 2);
    void *lib = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!lib) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    PFN_vkNegotiateLoaderICDInterfaceVersion negotiate = dlsym(lib, "vk_icdNegotiateLoaderICDInterfaceVersion");
    PFN_vkGetInstanceProcAddr get = dlsym(lib, "vk_icdGetInstanceProcAddr");
    uint32_t version = 7, api = 0, count = 0;
    CHECK(negotiate && get && negotiate(&version) == VK_SUCCESS);
    PFN_vkEnumerateInstanceVersion api_version = (void *)get(NULL, "vkEnumerateInstanceVersion");
    CHECK(api_version && api_version(&api) == VK_SUCCESS);
    printf("ICD %u Vulkan %u.%u.%u\n", version, VK_VERSION_MAJOR(api), VK_VERSION_MINOR(api), VK_VERSION_PATCH(api));
    PFN_vkEnumerateInstanceExtensionProperties list = (void *)get(NULL, "vkEnumerateInstanceExtensionProperties");
    CHECK(list && list(NULL, &count, NULL) == VK_SUCCESS && count > 0);
    VkExtensionProperties *props = calloc(count, sizeof(*props));
    CHECK(props && list(NULL, &count, props) == VK_SUCCESS);
    int wayland = 0;
    for (uint32_t i = 0; i < count; i++)
        wayland |= !strcmp(props[i].extensionName, "VK_KHR_wayland_surface");
    free(props);
    CHECK(wayland);
    const char *extensions[] = {"VK_KHR_surface", "VK_KHR_wayland_surface",
                                "VK_KHR_xcb_surface", "VK_KHR_xlib_surface"};
    VkInstanceCreateInfo info = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
        .enabledExtensionCount = 4, .ppEnabledExtensionNames = extensions};
    VkInstance instance;
    PFN_vkCreateInstance create = (void *)get(NULL, "vkCreateInstance");
    CHECK(create && create(&info, NULL, &instance) == VK_SUCCESS);
    CHECK(get(instance, "vkCreateWaylandSurfaceKHR"));
    CHECK(get(instance, "vkCreateXcbSurfaceKHR"));
    CHECK(get(instance, "vkCreateXlibSurfaceKHR"));
    PFN_vkDestroyInstance destroy = (void *)get(instance, "vkDestroyInstance");
    CHECK(destroy);
    destroy(instance, NULL);
    puts("Wayland + XCB + Xlib instance OK. No physical GPU tested.");
    return 0;
}
