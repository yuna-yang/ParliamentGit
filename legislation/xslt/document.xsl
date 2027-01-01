<?xml version="1.0" encoding="UTF-8"?>
<!-- Renders the project XML of a document as an HTML fragment. XSLT 1.0; run with all file and network access denied. -->
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:d="urn:parliamentgit:document:1" exclude-result-prefixes="d">
  <xsl:output method="html" encoding="UTF-8" indent="no"/>
  <xsl:param name="doc-base"/><!-- e.g. /d/55K3719/doc/ -->

  <xsl:template match="/d:document">
    <div class="doctext">
      <xsl:apply-templates select="d:page"/>
    </div>
  </xsl:template>

  <xsl:template match="d:page">
    <section aria-labelledby="page-{@n}">
      <h2 id="page-{@n}">Page <xsl:value-of select="@n"/></h2>
      <xsl:apply-templates select="d:band"/>
    </section>
  </xsl:template>

  <xsl:template match="d:band">
    <div class="band cols-{@columns}">
      <xsl:for-each select="d:column"><div><xsl:apply-templates select="d:block|d:not-read"/></div></xsl:for-each>
    </div>
  </xsl:template>

  <!-- One notice for the areas of a page that follow each other with the same reason, in whatever band or column; each
       keeps its anchor. Its link is no paragraph to cite. Lines of the page's margins have words of their own: they are
       a header or footer, not a passage of the text. The element before in reading order is looked up among siblings
       (the same column, else the last column before that holds anything, else the last band before): the preceding::
       axis takes time with the square of a page's areas, a minute for a long annex. -->
  <xsl:template match="d:not-read">
    <xsl:variable name="first" select="not(preceding-sibling::*)"/>
    <xsl:variable name="column" select="parent::*/preceding-sibling::*[*][1]"/>
    <xsl:variable name="band" select="parent::*/parent::*/preceding-sibling::d:band[*/*][1]"/>
    <xsl:variable name="before" select="(preceding-sibling::*[1] | $column[$first]/*[last()]
        | $band[$first and not($column)]/*[*][last()]/*[last()])[self::d:not-read]"/>
    <xsl:choose>
      <xsl:when test="$before = . and boolean($before/@margin) = boolean(@margin)">
        <span id="{@id}"></span>
      </xsl:when>
      <xsl:when test="@margin">
        <p id="{@id}" class="gap">
          <a class="anchor gap-anchor" href="#{@id}"><xsl:value-of select="@id"/></a>
          <xsl:text> </xsl:text>Lines in the top or bottom margin of page <xsl:value-of select="ancestor::d:page/@n"/>, where page headers and footers are printed, could not be read: <xsl:value-of select="."/>.</p>
      </xsl:when>
      <xsl:otherwise>
        <p id="{@id}" class="gap">
          <a class="anchor gap-anchor" href="#{@id}"><xsl:value-of select="@id"/></a>
          <xsl:text> </xsl:text>This passage could not be read: <xsl:value-of select="."/>. It is printed on page <xsl:value-of select="ancestor::d:page/@n"/> of the PDF.</p>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <xsl:template match="d:block">
    <p id="{@id}" class="blk">
      <xsl:if test="@role = 'footnote'"><xsl:attribute name="class">blk footnote</xsl:attribute></xsl:if>
      <xsl:if test="@lang != 'und'"><xsl:attribute name="lang"><xsl:value-of select="@lang"/></xsl:attribute></xsl:if>
      <a class="anchor" href="#{@id}">
        <xsl:attribute name="title">
          <xsl:choose>
            <xsl:when test="@lang = 'fr'">French</xsl:when>
            <xsl:when test="@lang = 'nl'">Dutch</xsl:when>
            <xsl:when test="@lang = 'de'">German</xsl:when>
            <xsl:otherwise>language not determined</xsl:otherwise>
          </xsl:choose>
          <xsl:if test="@role = 'footnote'">, footnote</xsl:if>
        </xsl:attribute>
        <xsl:value-of select="@id"/>
      </a>
      <xsl:text> </xsl:text>
      <xsl:for-each select="d:line">
        <xsl:apply-templates/>
        <xsl:if test="position() != last()"><br/></xsl:if>
      </xsl:for-each>
    </p>
  </xsl:template>

  <xsl:template match="d:ref[@status = 'resolved' and @page]">
    <a class="xref" href="{$doc-base}{@document}/#page-{@page}"><xsl:value-of select="."/></a>
  </xsl:template>

  <xsl:template match="d:ref[@status = 'resolved' and not(@page)]">
    <a class="xref" href="{$doc-base}{@document}/"><xsl:value-of select="."/></a>
  </xsl:template>

  <xsl:template match="d:ref">
    <span class="xref" title="This reference could not be opened here: {@status}"><xsl:value-of select="."/></span>
  </xsl:template>
</xsl:stylesheet>
