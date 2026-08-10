"""kage _vision_ocr — VNRecognizeTextRequest subprocess target.

Called as: python -m kage._vision_ocr <image_path>
Prints OCR text (one observation per line) to stdout and exits.
All Vision framework memory freed on process exit (MF-1 isolation).
"""
import sys


def _ocr(img_path: str) -> None:
    from CoreImage import CIImage
    from Foundation import NSURL
    from Vision import VNImageRequestHandler, VNRecognizeTextRequest

    results: list[str] = []

    def callback(request, error):
        if error or not request.results():
            return
        for obs in request.results():
            candidates = obs.topCandidates_(1)
            if candidates:
                text = candidates[0].string()
                if text:
                    results.append(text)

    input_url = NSURL.fileURLWithPath_(img_path)
    input_image = CIImage.imageWithContentsOfURL_(input_url)
    if input_image is None:
        return

    handler = VNImageRequestHandler.alloc().initWithCIImage_options_(input_image, None)
    request = VNRecognizeTextRequest.alloc().initWithCompletionHandler_(callback)
    request.setRecognitionLevel_(0)  # accurate
    handler.performRequests_error_([request], None)
    print("\n".join(results))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(1)
    _ocr(sys.argv[1])
