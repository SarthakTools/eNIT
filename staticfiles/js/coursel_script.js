 pdfjsLib.GlobalWorkerOptions.workerSrc =
            "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";

        function escapePdfText(value) {
            return value.replace(/[\\()]/g, "\\$&");
        }

        function createSamplePdf(title, firstLine, secondLine) {
            const content = [
                "BT",
                "/F1 30 Tf",
                "72 700 Td",
                `(${escapePdfText(title)}) Tj`,
                "/F1 16 Tf",
                "0 -44 Td",
                `(${escapePdfText(firstLine)}) Tj`,
                "0 -28 Td",
                `(${escapePdfText(secondLine)}) Tj`,
                "ET"
            ].join("\n");

            const objects = [
                "<< /Type /Catalog /Pages 2 0 R >>",
                "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
                "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
                `<< /Length ${content.length} >>\nstream\n${content}\nendstream`
            ];

            let source = "%PDF-1.4\n";
            const offsets = [0];

            objects.forEach(function (object, index) {
                offsets.push(source.length);
                source += `${index + 1} 0 obj\n${object}\nendobj\n`;
            });

            const crossReferenceOffset = source.length;
            source += `xref\n0 ${objects.length + 1}\n`;
            source += "0000000000 65535 f \n";
            offsets.slice(1).forEach(function (offset) {
                source += `${String(offset).padStart(10, "0")} 00000 n \n`;
            });
            source += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\n`;
            source += `startxref\n${crossReferenceOffset}\n%%EOF`;

            return new TextEncoder().encode(source);
        }

        function createSlide(name, title, firstLine, secondLine) {
            const bytes = createSamplePdf(title, firstLine, secondLine);
            return {
                name: name,
                type: "pdf",
                page: 1,
                bytes: bytes,
                downloadUrl: URL.createObjectURL(new Blob([bytes], { type: "application/pdf" })),
                documentPromise: null
            };
        }

        const slides = [
            createSlide("Weekend Travel Plan", "Weekend Travel Plan", "Day 1: Explore the old town.", "Day 2: Visit the coast and local market."),
            createSlide("Project Checklist", "Project Checklist", "Plan the work and assign clear owners.", "Review progress and record completed tasks."),
            createSlide("Reading Notes", "Reading Notes", "Capture the main ideas as you read.", "Summarize key points for later reference.")
        ];

        const viewer = document.getElementById("slideViewer");
        const slideCount = document.getElementById("slideCount");
        const zoomLabel = document.getElementById("zoomLabel");
        const downloadLink = document.getElementById("downloadPdf");
        const previousButton = document.getElementById("previousSlide");
        const nextButton = document.getElementById("nextSlide");
        const zoomOutButton = document.getElementById("zoomOut");
        const zoomInButton = document.getElementById("zoomIn");
        let currentSlide = 0;
        let zoom = 0.9;
        let renderId = 0;
        let activeRenderTask = null;

        async function renderSlide() {
            const thisRenderId = ++renderId;
            const slide = slides[currentSlide];

            if (activeRenderTask) {
                activeRenderTask.cancel();
                activeRenderTask = null;
            }

            viewer.replaceChildren();
            slideCount.textContent = `${currentSlide + 1} / ${slides.length}`;
            zoomLabel.textContent = `${Math.round(zoom * 100)}%`;
            downloadLink.href = slide.downloadUrl;
            downloadLink.download = `${slide.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.pdf`;

            try {
                if (slide.type === "image") {
                    const image = new Image();
                    image.src = slide.src;
                    image.alt = slide.name;
                    viewer.appendChild(image);
                    return;
                }

                if (!slide.documentPromise) {
                    slide.documentPromise = pdfjsLib.getDocument({ data: slide.bytes }).promise;
                }
                const pdf = await slide.documentPromise;
                if (thisRenderId !== renderId) {
                    return;
                }

                const page = await pdf.getPage(slide.page);
                if (thisRenderId !== renderId) {
                    return;
                }

                const viewport = page.getViewport({ scale: zoom });
                const outputScale = window.devicePixelRatio || 1;
                const scrollArea = document.createElement("div");
                const canvas = document.createElement("canvas");
                const context = canvas.getContext("2d");

                if (!context) {
                    throw new Error("Could not create a canvas context for the PDF.");
                }

                scrollArea.className = "pdf-scroll";
                canvas.width = Math.ceil(viewport.width * outputScale);
                canvas.height = Math.ceil(viewport.height * outputScale);
                canvas.style.width = `${Math.ceil(viewport.width)}px`;
                canvas.style.height = `${Math.ceil(viewport.height)}px`;
                scrollArea.appendChild(canvas);
                viewer.appendChild(scrollArea);

                const task = page.render({
                    canvasContext: context,
                    viewport: viewport,
                    transform: outputScale === 1 ? null : [outputScale, 0, 0, outputScale, 0, 0]
                });
                activeRenderTask = task;
                await task.promise;

                if (activeRenderTask === task) {
                    activeRenderTask = null;
                }
            } catch (error) {
                if (thisRenderId !== renderId) {
                    return;
                }
                if (error.name === "RenderingCancelledException") {
                    return;
                }

                console.error("Unable to render the PDF slide.", error);
                viewer.textContent = "The PDF could not be rendered. Check the browser console for details.";
            }
        }

        previousButton.addEventListener("click", function () {
            currentSlide = (currentSlide - 1 + slides.length) % slides.length;
            renderSlide();
        });

        nextButton.addEventListener("click", function () {
            currentSlide = (currentSlide + 1) % slides.length;
            renderSlide();
        });

        zoomOutButton.addEventListener("click", function () {
            zoom = Math.max(0.5, Math.round((zoom - 0.1) * 10) / 10);
            renderSlide();
        });

        zoomInButton.addEventListener("click", function () {
            zoom = Math.min(2.5, Math.round((zoom + 0.1) * 10) / 10);
            renderSlide();
        });

        window.addEventListener("pagehide", function () {
            slides.forEach(function (slide) {
                URL.revokeObjectURL(slide.downloadUrl);
            });
        });

        renderSlide();