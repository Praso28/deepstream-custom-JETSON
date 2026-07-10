#include "nvdsinfer_custom_impl.h"
#include <vector>

extern "C" bool NvDsInferParseYolo26(
    std::vector<NvDsInferLayerInfo> const& outputLayersInfo,
    NvDsInferNetworkInfo const& networkInfo,
    NvDsInferParseDetectionParams const& detectionParams,
    std::vector<NvDsInferParseObjectInfo>& objectList)
{
    float* output = (float*)outputLayersInfo[0].buffer;
    int num_boxes = outputLayersInfo[0].inferDims.d[1]; // 300

    for (int i = 0; i < num_boxes; ++i) {
        float* box_ptr = output + (i * 6);

        float conf = box_ptr[4];
        int class_id = (int)box_ptr[5];

        // 1. HARD SAFETY CHECK: Ignore padding/invalid rows
        // Prevents the array out-of-bounds "-1" memory leak
        if (class_id < 0 || class_id >= int(detectionParams.numClassesConfigured) || conf <= 0.0f) {
            continue; 
        }

        // 2. Now it is completely safe to check the array threshold
        if (conf >= detectionParams.perClassThreshold[class_id]) {
            float xmin = box_ptr[0];
            float ymin = box_ptr[1];
            float xmax = box_ptr[2];
            float ymax = box_ptr[3];

            NvDsInferParseObjectInfo obj;
            obj.classId = class_id;
            obj.detectionConfidence = conf;

            // DeepStream strictly expects: Left, Top, Width, Height
            obj.left = xmin;
            obj.top = ymin;
            obj.width = xmax - xmin;   // Calculate true width
            obj.height = ymax - ymin;  // Calculate true height

            objectList.push_back(obj);
        }
    }
    return true;
}
