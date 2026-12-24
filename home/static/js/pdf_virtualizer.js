(function (window) {
    window.renderPdfPagesOnDemand = function (
        pdf,
        scrollArea,
        getViewport,
        isActive
    ) {
        let cancelled = false;
        let observer = null;
        const activeTasks = new Set();
        const loadingPages = new Set();
        const renderedPages = new Set();
        const placeholders = [];

        function cancel() {
            cancelled = true;
            if (observer) observer.disconnect();
            activeTasks.forEach(function (task) {
                task.cancel();
            });
            activeTasks.clear();
        }

        async function renderPage(pageNumber) {
            if (
                cancelled ||
                !isActive() ||
                loadingPages.has(pageNumber) ||
                renderedPages.has(pageNumber)
            ) {
                return;
            }

            loadingPages.add(pageNumber);
            const placeholder = placeholders[pageNumber - 1];
            let renderTask = null;

            try {
                const page = await pdf.getPage(pageNumber);
                if (cancelled || !isActive()) return;

                const viewport = getViewport(page, scrollArea);
                const outputScale = window.devicePixelRatio || 1;
                const canvas = document.createElement("canvas");
                const context = canvas.getContext("2d");
                if (!context) {
                    throw new Error("Could not create canvas context.");
                }

                canvas.width = Math.ceil(viewport.width * outputScale);
                canvas.height = Math.ceil(viewport.height * outputScale);
                canvas.style.width = `${Math.ceil(viewport.width)}px`;
                canvas.style.height = `${Math.ceil(viewport.height)}px`;
                placeholder.style.width = canvas.style.width;
                placeholder.style.height = canvas.style.height;
                placeholder.replaceChildren(canvas);

                renderTask = page.render({
                    canvasContext: context,
                    viewport: viewport,
                    transform: outputScale === 1
                        ? null
                        : [outputScale, 0, 0, outputScale, 0, 0]
                });
                activeTasks.add(renderTask);
                await renderTask.promise;
                renderedPages.add(pageNumber);
            } catch (error) {
                if (
                    !cancelled &&
                    isActive() &&
                    error.name !== "RenderingCancelledException"
                ) {
                    console.error(`Unable to render PDF page ${pageNumber}:`, error);
                    placeholder.textContent = "Could not render this page.";
                }
            } finally {
                loadingPages.delete(pageNumber);
                if (renderTask) activeTasks.delete(renderTask);
            }
        }

        async function initialize() {
            const firstPage = await pdf.getPage(1);
            if (cancelled || !isActive()) return;

            const firstViewport = getViewport(firstPage, scrollArea);
            for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber++) {
                const placeholder = document.createElement("div");
                placeholder.className = "pdf-page-placeholder";
                placeholder.style.width = `${Math.ceil(firstViewport.width)}px`;
                placeholder.style.height = `${Math.ceil(firstViewport.height)}px`;
                placeholder.setAttribute("aria-label", `Page ${pageNumber}`);
                placeholders.push(placeholder);
                scrollArea.appendChild(placeholder);
            }

            if ("IntersectionObserver" in window) {
                observer = new IntersectionObserver(function (entries) {
                    entries.forEach(function (entry) {
                        if (!entry.isIntersecting) return;
                        const pageNumber = Number(entry.target.dataset.pageNumber);
                        observer.unobserve(entry.target);
                        renderPage(pageNumber);
                    });
                }, {
                    root: scrollArea,
                    rootMargin: "500px 0px"
                });

                placeholders.forEach(function (placeholder, index) {
                    placeholder.dataset.pageNumber = String(index + 1);
                    observer.observe(placeholder);
                });
            } else {
                for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber++) {
                    await renderPage(pageNumber);
                }
                return;
            }

            renderPage(1);
        }

        initialize().catch(function (error) {
            if (!cancelled && isActive()) {
                console.error("Unable to initialize the PDF viewer:", error);
                scrollArea.textContent = "Could not open this PDF.";
            }
        });

        return { cancel: cancel };
    };
})(window);
